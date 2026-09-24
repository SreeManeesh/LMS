# Copyright (c) 2026, Frappe and contributors
# For license information, please see license.txt

"""Centralized grading engine and APIs for the LMS.

This module is the single place that knows how score flows from a
question -> problem submission -> assignment record -> assignment type ->
course grade. It also hosts the course grading configuration APIs
(grade ranges, assignment types, weights, droppables, grace period).

Security model
--------------
- Every whitelisted method is type-annotated and checks `frappe.session.user`.
- Students may only write to their own problem submissions.
- Instructor-only surfaces call `_require_grade_permission`.
- Untrusted code (Custom JavaScript / Custom Python / Circuit Schematic
  Builder) is never executed on the server. Those types are routed to manual
  grading until a sandbox exists.
- Mathematical expressions are evaluated with a restricted tokenizer and
  shunting-yard evaluator (no eval / exec).
"""

import json
import math
import re

import frappe
from frappe import _
from frappe.utils import add_to_date, now_datetime

from lms.lms.doctype.lms_question.lms_question import (
	QUESTION_OPTION_FIELDS,
	_load_question_config,
)
from lms.lms.doctype.lms_quiz.lms_quiz import (
	_parse_json_arg,
	check_input_answers,
	check_numeric_answer,
	verify_answer,
)
from lms.lms.utils import has_course_instructor_role

# ---------------------------------------------------------------------------
# Type registry
# ---------------------------------------------------------------------------

OPTION_BASED_TYPES = {"Choices", "Dropdown", "Multiple Select"}

FREE_TEXT_TYPES = {"User Input", "Text Input", "Open Ended"}

AUTO_GRADED_TYPES = {
	"Choices",
	"Dropdown",
	"Multiple Select",
	"User Input",
	"Text Input",
	"Numeric Input",
	"Drag and Drop",
	"Image Mapped Input",
	"Math Expression Input",
	"Adaptive Hint Problem",
}

# Advanced types that are safe to scaffold but whose evaluation must be
# performed by a human until a sandboxed execution environment exists.
MANUAL_GRADED_TYPES = {
	"Staff Graded Points",
	"Blank Common Problem",
	"Custom JavaScript",
	"Custom Python",
	"Circuit Schematic Builder",
	"Open Ended",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _requires(condition, message, exc=frappe.PermissionError):
	if not condition:
		frappe.throw(_(message), exc)


def _is_privileged():
	roles = frappe.get_roles()
	if "System Manager" in roles:
		return True
	return any(role in roles for role in ("Moderator", "Course Creator", "Batch Evaluator"))


def _can_grade(course):
	if _is_privileged():
		return True
	return has_course_instructor_role(course)


def _require_grade_permission(course):
	_requires(
		_can_grade(course),
		"You do not have permission to manage grading for this course.",
	)


def _require_enrolled(course, lesson=None):
	user = frappe.session.user
	if user == "Guest":
		frappe.throw(_("Please login to continue."), frappe.AuthenticationError)
	if _can_grade(course):
		return
	if frappe.db.exists("LMS Enrollment", {"course": course, "member": user}):
		return
	# Preview lessons are viewable without enrollment.
	if lesson and frappe.db.get_value("Course Lesson", lesson, "include_in_preview"):
		return
	frappe.throw(_("You are not enrolled in this course."), frappe.PermissionError)


def _parse_value(raw):
	"""Parse a JSON-encoded answer value, falling back to the raw string."""
	if raw is None or raw == "":
		return ""
	try:
		return json.loads(raw)
	except (TypeError, ValueError):
		return raw


def _normalize_json_arg(value):
	"""Whitelisted methods may receive JSON either as a string or, when the
	body is JSON, as an already-parsed structure."""
	if value is None or value == "":
		return []
	if isinstance(value, (list, dict)):
		return value
	return _parse_json_arg(value, _("payload"))


def _load_json(value, default=None):
	if not value:
		return default if default is not None else []
	try:
		parsed = json.loads(value)
	except (TypeError, ValueError):
		return default if default is not None else []
	return parsed if parsed is not None else default


def _hint_lines(question_doc):
	if not question_doc.hints:
		return []
	return [line.strip() for line in question_doc.hints.splitlines() if line.strip()]


# ---------------------------------------------------------------------------
# Course grading configuration
# ---------------------------------------------------------------------------


@frappe.whitelist()
def get_course_grading(course: str) -> dict:
	"""Return the course grading configuration for the grading page."""
	course_doc = frappe.get_doc("LMS Course", course)
	bands = [
		{
			"min_percent": band.min_percent,
			"max_percent": band.max_percent,
			"grade": band.grade,
			"is_pass": band.is_pass,
		}
		for band in course_doc.get("grade_bands", [])
	]
	types = [
		{
			"name": at.name,
			"title": at.title,
			"abbreviation": at.abbreviation,
			"weight": at.weight,
			"total_count": at.total_count,
			"droppable_count": at.droppable_count,
		}
		for at in course_doc.get("assignment_types", [])
	]
	return {
		"grading_enabled": course_doc.grading_enabled,
		"grace_period_minutes": course_doc.grace_period_minutes,
		"grade_bands": bands,
		"assignment_types": types,
		"validation": _validate_grading_config(course_doc),
	}


@frappe.whitelist()
def save_course_grading(
	course: str,
	grade_bands: str | list = None,
	assignment_types: str | list = None,
	grace_period_minutes: int = 0,
	grading_enabled: bool = False,
) -> dict:
	"""Save the full course grading configuration (bands, types, grace period)."""
	_require_grade_permission(course)

	course_doc = frappe.get_doc("LMS Course", course)
	bands = _normalize_json_arg(grade_bands)
	types = _normalize_json_arg(assignment_types)

	course_doc.grading_enabled = bool(grading_enabled)
	course_doc.grace_period_minutes = int(grace_period_minutes or 0)

	course_doc.grade_bands = []
	for band in bands:
		course_doc.append(
			"grade_bands",
			{
				"min_percent": band.get("min_percent"),
				"max_percent": band.get("max_percent"),
				"grade": band.get("grade"),
				"is_pass": band.get("is_pass"),
			},
		)

	course_doc.assignment_types = []
	for at in types:
		course_doc.append(
			"assignment_types",
			{
				"title": at.get("title"),
				"abbreviation": at.get("abbreviation"),
				"weight": at.get("weight"),
				"total_count": at.get("total_count"),
				"droppable_count": at.get("droppable_count"),
			},
		)

	# Reject invalid configurations instead of persisting them: weights must
	# total 100%, droppable <= total, minima < maxima, at least one pass band.
	validation = _validate_grading_config(course_doc)
	if not validation["valid"]:
		frappe.throw(
			_("Invalid grading configuration: ") + " ".join(validation["errors"]),
			frappe.ValidationError,
		)

	course_doc.save(ignore_permissions=True)
	frappe.db.commit()
	return get_course_grading(course)


def _validate_grading_config(course_doc) -> dict:
	errors = []
	bands = course_doc.get("grade_bands", []) or []
	types = course_doc.get("assignment_types", []) or []

	if bands:
		prev_max = None
		for band in bands:
			if (band.min_percent or 0) >= (band.max_percent or 0):
				errors.append(_("Grade band {0} has a minimum >= maximum.").format(band.grade))
			if prev_max is not None and (band.min_percent or 0) < prev_max:
				errors.append(_("Grade bands overlap for {0}.").format(band.grade))
			prev_max = band.max_percent
		if not any(band.is_pass for band in bands):
			errors.append(_("At least one grade band must be a passing grade."))

	if course_doc.grading_enabled and not types:
		errors.append(_("Add at least one assignment type."))

	if types:
		weight_sum = sum(float(at.weight or 0) for at in types)
		if weight_sum != 100:
			errors.append(
				_("Assignment type weights must total 100% (currently {0}%).").format(weight_sum)
			)
		for at in types:
			title = at.title or at.name
			if (at.weight or 0) < 0:
				errors.append(_("Weight for {0} cannot be negative.").format(title))
			if clean_int(at.droppable_count) < 0:
				errors.append(_("Droppable count for {0} cannot be negative.").format(title))
			if clean_int(at.droppable_count) > clean_int(at.total_count):
				errors.append(
					_("Droppable count for {0} exceeds its total number.").format(title)
				)

	return {"valid": not errors, "errors": errors}


def clean_int(value):
	try:
		return int(value or 0)
	except (TypeError, ValueError):
		return 0


# ---------------------------------------------------------------------------
# Category / droppable math
# ---------------------------------------------------------------------------


def compute_category_score(records, total_count, droppable_count):
	"""Score one assignment-type category for one member.

	Missing (unsubmitted) assignments count as 0. The lowest
	`droppable_count` percentages are excluded and the rest are averaged.

	Returns a dict describing the calculation so it can be shown to users:
	eligible count, dropped count, kept count, per-slot percentages and the
	category average.
	"""
	total = max(clean_int(total_count), 0)
	droppable = min(max(clean_int(droppable_count), 0), total)
	records = records or []

	percentages = []
	for index in range(total):
		record = records[index] if index < len(records) else None
		if record and record.get("percentage") is not None:
			percentages.append(float(record["percentage"]))
		else:
			percentages.append(0.0)

	dropped_indices = []
	if droppable:
		order = sorted(range(len(percentages)), key=lambda i: percentages[i])
		dropped_indices = sorted(order[:droppable])

	kept = [pct for i, pct in enumerate(percentages) if i not in dropped_indices]
	average = round(sum(kept) / len(kept), 2) if kept else 0.0

	return {
		"average": average,
		"eligible": total,
		"dropped_count": len(dropped_indices),
		"dropped_indices": dropped_indices,
		"kept_count": len(kept),
		"percentages": percentages,
	}


def _grade_from_bands(course_doc, percentage):
	bands = course_doc.get("grade_bands", []) or []
	for band in bands:
		if (band.min_percent or 0) <= percentage <= (band.max_percent or 0):
			return band.grade, bool(band.is_pass)
	return None, False


def compute_course_grade(course, member, commit=True):
	"""Compute and persist a member's overall course grade.

	Flow: assignment records -> category average (droppables applied) ->
	weighted sum across assignment types -> percentage -> grade band.
	"""
	course_doc = frappe.get_doc("LMS Course", course)
	if not course_doc.grading_enabled:
		return None

	weighted_sum = 0.0
	total_weight = 0.0
	categories = []

	for at in course_doc.get("assignment_types", []) or []:
		all_records = frappe.get_all(
			"LMS Assignment Record",
			filters={"course": course, "member": member},
			fields=[
				"name",
				"assignment_type",
				"assignment_type_title",
				"assignment_title",
				"score",
				"max_score",
				"percentage",
				"submission_status",
				"is_dropped",
			],
			order_by="creation asc",
		)
		# A record belongs to a category when linked to the child row by name,
		# or when its title snapshot matches the category title.
		records = [
			record
			for record in all_records
			if record.get("assignment_type") == at.name
			or (record.get("assignment_type_title") or "") == (at.title or "")
		]
		category = compute_category_score(records, at.total_count, at.droppable_count)
		weight = float(at.weight or 0)
		weighted_sum += category["average"] * weight / 100.0
		total_weight += weight

		categories.append(
			{
				"title": at.title,
				"abbreviation": at.abbreviation,
				"weight": weight,
				"average": category["average"],
				"eligible": category["eligible"],
				"kept_count": category["kept_count"],
				"dropped_count": category["dropped_count"],
				"records": [
					{
						"assignment_title": record.get("assignment_title"),
						"score": record.get("score"),
						"max_score": record.get("max_score"),
						"percentage": record.get("percentage"),
						"submission_status": record.get("submission_status"),
						"is_dropped": record.get("is_dropped"),
					}
					for record in records
				],
			}
		)

	if total_weight <= 0:
		return None

	percentage = round(weighted_sum / total_weight * 100.0, 2)
	grade, is_pass = _grade_from_bands(course_doc, percentage)

	breakdown = {
		"categories": categories,
		"percentage": percentage,
		"grade": grade,
		"is_pass": is_pass,
	}

	existing = frappe.db.get_value(
		"LMS Course Grade", {"course": course, "member": member}, "name"
	)
	grade_doc = (
		frappe.get_doc("LMS Course Grade", existing)
		if existing
		else frappe.new_doc("LMS Course Grade")
	)
	grade_doc.update(
		{
			"course": course,
			"member": member,
			"percentage": percentage,
			"grade": grade or "",
			"is_pass": 1 if is_pass else 0,
			"breakdown": json.dumps(breakdown, indent=2, default=str),
		}
	)
	grade_doc.save(ignore_permissions=True)
	if commit:
		frappe.db.commit()
	return breakdown


# ---------------------------------------------------------------------------
# Question-level grading
# ---------------------------------------------------------------------------


def check_problem_answer(question_doc, question_type, answer) -> dict:
	"""Grade a single problem answer. Never mutates anything.

	Returns {correct, score, max_score, needs_manual_grading, reason}.
	"""
	marks = float(question_doc.marks or 1)
	qtype = question_type or question_doc.type

	if qtype in MANUAL_GRADED_TYPES:
		return {
			"correct": False,
			"score": 0.0,
			"max_score": marks,
			"needs_manual_grading": True,
			"reason": _("This problem type requires an instructor to grade."),
		}

	if qtype in OPTION_BASED_TYPES:
		answers = answer if isinstance(answer, list) else ([answer] if answer is not None else [])
		try:
			correct = verify_answer(question_doc.name, [str(a) for a in answers])
		except TypeError:
			correct = False
		return _result(bool(correct), marks)

	if qtype in ("User Input", "Text Input", "Adaptive Hint Problem"):
		value = str(answer if answer is not None else "")
		correct = check_input_answers(question_doc.name, value) == 1
		return _result(correct, marks)

	if qtype == "Numeric Input":
		value = None
		if isinstance(answer, (int, float)):
			value = answer
		elif isinstance(answer, str) and answer.strip():
			try:
				value = float(answer)
			except ValueError:
				value = None
		correct = check_numeric_answer(question_doc.name, value) == 1
		return _result(correct, marks)

	if qtype == "Drag and Drop":
		return _result(_grade_drag_drop(question_doc, answer), marks)

	if qtype == "Image Mapped Input":
		return _result(_grade_image_map(question_doc, answer), marks)

	if qtype == "Math Expression Input":
		return _result(_grade_math_input(question_doc, answer), marks)

	# Unknown type: do not auto-credit; flag for manual review.
	return {
		"correct": False,
		"score": 0.0,
		"max_score": marks,
		"needs_manual_grading": True,
		"reason": _("Unsupported problem type."),
	}


def _result(correct, marks):
	return {
		"correct": bool(correct),
		"score": marks if correct else 0.0,
		"max_score": marks,
		"needs_manual_grading": False,
		"reason": None,
	}


def _grade_drag_drop(question_doc, answer):
	config = _load_question_config(question_doc)
	mapping = config.get("mapping") or {}
	if not isinstance(answer, dict):
		return False
	for item_id, group_id in mapping.items():
		if answer.get(item_id) != group_id:
			return False
	return True


def _grade_image_map(question_doc, answer):
	config = _load_question_config(question_doc)
	correct = config.get("correct_region")
	if isinstance(answer, dict):
		answer = answer.get("region")
	return answer == correct


def _grade_math_input(question_doc, answer):
	config = _load_question_config(question_doc)
	if isinstance(answer, dict):
		answer = answer.get("expression", "")
	if not isinstance(answer, str) or not answer.strip():
		return False
	try:
		tolerance = float(config.get("tolerance", 0.001) or 0.001)
	except (TypeError, ValueError):
		tolerance = 0.001

	try:
		student_value = safe_eval_math(answer)
	except ValueError:
		return False

	for accepted in config.get("answers") or []:
		try:
			expected_value = safe_eval_math(str(accepted))
		except ValueError:
			continue
		if abs(student_value - expected_value) <= tolerance:
			return True
	return False


# ---------------------------------------------------------------------------
# Safe math expression evaluation (no eval / exec)
# ---------------------------------------------------------------------------

_MATH_TOKEN_RE = re.compile(r"\s*([0-9]+(?:\.[0-9]*)?|\.[0-9]+|[+\-*/^(),]|[a-zA-Z_][a-zA-Z0-9_]*)")
_MATH_FUNCTIONS = {
	"sqrt": math.sqrt,
	"abs": abs,
	"floor": math.floor,
	"ceil": math.ceil,
	"sin": math.sin,
	"cos": math.cos,
	"tan": math.tan,
	"log": math.log10,
	"ln": math.log,
	"exp": math.exp,
}
_MATH_CONSTANTS = {"pi": math.pi, "e": math.e}


def _math_tokenize(expression):
	tokens = []
	pos = 0
	text = expression.strip().lower().replace("×", "*").replace("÷", "/").replace("−", "-")
	while pos < len(text):
		match = _MATH_TOKEN_RE.match(text, pos)
		if not match:
			raise ValueError(_("Invalid character in expression at position {0}.").format(pos))
		raw = match.group(1)
		if raw[0].isdigit() or raw[0] == ".":
			tokens.append(float(raw))
		elif raw in _MATH_CONSTANTS:
			tokens.append(_MATH_CONSTANTS[raw])
		elif raw in _MATH_FUNCTIONS or raw in "+-*/^(),":
			tokens.append(raw)
		else:
			raise ValueError(_("Unknown token '{0}' in expression.").format(raw))
		pos = match.end()
	return tokens


def safe_eval_math(expression: str) -> float:
	"""Evaluate a restricted arithmetic expression with a shunting-yard parser.

	Supported: numbers, + - * / ^ ( ), commas, pi, e, and a fixed set of
	math functions. Raises ValueError for anything else, so untrusted
	student input can never reach Python evaluation.
	"""
	tokens = _math_tokenize(expression)
	precedence = {"+": 1, "-": 1, "*": 2, "/": 2, "^": 3}
	output = []
	operators = []

	for token in tokens:
		if isinstance(token, float):
			output.append(token)
		elif token == ",":
			while operators and operators[-1] != "(":
				output.append(operators.pop())
			if not operators:
				raise ValueError(_("Unbalanced parentheses."))
		elif token == "(":
			operators.append(token)
		elif token == ")":
			while operators and operators[-1] != "(":
				output.append(operators.pop())
			if not operators:
				raise ValueError(_("Unbalanced parentheses."))
			operators.pop()
			if operators and operators[-1] in _MATH_FUNCTIONS:
				output.append(operators.pop())
		elif token in _MATH_FUNCTIONS:
			operators.append(token)
		elif token in precedence:
			while operators and operators[-1] in precedence:
				top = operators[-1]
				if top != "^" and precedence[top] >= precedence[token]:
					output.append(operators.pop())
				else:
					break
			operators.append(token)
		else:  # pragma: no cover - tokenizer prevents this
			raise ValueError(_("Unknown token '{0}'.").format(token))

	while operators:
		op = operators.pop()
		if op in "()":
			raise ValueError(_("Unbalanced parentheses."))
		output.append(op)

	stack = []
	for token in output:
		if isinstance(token, float):
			stack.append(token)
		elif token in _MATH_FUNCTIONS:
			if not stack:
				raise ValueError(_("Not enough operands."))
			value = stack.pop()
			try:
				stack.append(_MATH_FUNCTIONS[token](value))
			except (ValueError, OverflowError, ZeroDivisionError) as exc:
				raise ValueError(_("Could not evaluate '{0}'.").format(token)) from exc
		elif token in ("+", "-", "*", "/", "^"):
			if len(stack) < 2:
				raise ValueError(_("Not enough operands."))
			right = stack.pop()
			left = stack.pop()
			if token == "+":
				stack.append(left + right)
			elif token == "-":
				stack.append(left - right)
			elif token == "*":
				stack.append(left * right)
			elif token == "/":
				if right == 0:
					raise ValueError(_("Division by zero."))
				stack.append(left / right)
			else:
				stack.append(left**right)
		else:  # pragma: no cover
			raise ValueError(_("Unknown token '{0}'.").format(token))

	if len(stack) != 1:
		raise ValueError(_("Invalid expression."))
	return stack[0]


# ---------------------------------------------------------------------------
# Problem submission APIs
# ---------------------------------------------------------------------------


def _get_or_create_submission(course, lesson, question, member):
	existing = frappe.db.get_value(
		"LMS Problem Submission",
		{"course": course, "lesson": lesson, "question": question, "member": member},
		"name",
	)
	if existing:
		return frappe.get_doc("LMS Problem Submission", existing)

	submission = frappe.new_doc("LMS Problem Submission")
	submission.update(
		{
			"course": course,
			"lesson": lesson,
			"member": member,
			"question": question,
			"max_score": 1,
			"submitted_on": now_datetime(),
			"last_attempt_on": now_datetime(),
			"answer_history": "[]",
		}
	)
	return submission


@frappe.whitelist()
def get_problem(course: str, question: str, lesson: str = "") -> dict:
	"""Return student-facing problem display data. Answer keys are never exposed.

	Option texts, drag-drop groups+items and image-map regions are served,
	but correctness flags, correct regions and accepted expressions are not.
	"""
	_require_enrolled(course, lesson)
	doc = frappe.get_doc("LMS Question", question)
	qtype = doc.type

	payload = {
		"name": doc.name,
		"question": doc.question,
		"type": qtype,
		"marks": doc.marks or 1,
		"image": doc.image,
		"max_attempts": doc.max_attempts or 0,
		"hints_total": len(_hint_lines(doc)),
	}

	if qtype in OPTION_BASED_TYPES:
		# Option text only - `is_correct_*` stays on the server.
		payload["options"] = [
			{"field": field, "text": doc.get(field)}
			for field in QUESTION_OPTION_FIELDS
			if doc.get(field)
		]
	elif qtype == "Numeric Input":
		payload["tolerance"] = doc.tolerance or 0
	elif qtype == "Drag and Drop":
		config = _load_question_config(doc)
		payload["groups"] = config.get("groups") or []
		payload["items"] = config.get("items") or []
	elif qtype == "Image Mapped Input":
		config = _load_question_config(doc)
		payload["regions"] = config.get("regions") or []
	elif qtype == "Math Expression Input":
		config = _load_question_config(doc)
		payload["tolerance"] = config.get("tolerance", 0.001)

	return payload


@frappe.whitelist()
def get_problem_state(course: str, lesson: str, question: str) -> dict:
	"""Return the current member's attempts/hints state for a problem."""
	_require_enrolled(course, lesson)
	user = frappe.session.user
	submission = frappe.db.get_value(
		"LMS Problem Submission",
		{"course": course, "lesson": lesson, "question": question, "member": user},
		["name", "attempts", "hints_used", "status", "is_correct", "score", "max_score", "feedback"],
		as_dict=1,
	)
	if not submission:
		return {
			"attempts": 0,
			"hints_used": 0,
			"status": None,
			"is_correct": False,
			"score": None,
			"max_score": None,
			"feedback": None,
		}
	return submission


@frappe.whitelist()
def submit_problem(
	course: str,
	lesson: str,
	question: str,
	answer: str | float | int | bool | list | dict = "",
	question_type: str = "",
) -> dict:
	"""Grade a student's answer to an in-lesson problem and record the attempt."""
	_require_enrolled(course, lesson)
	question_doc = frappe.get_doc("LMS Question", question)
	qtype = question_type or question_doc.type
	max_attempts = clean_int(question_doc.max_attempts)

	submission = _get_or_create_submission(course, lesson, question, frappe.session.user)
	if max_attempts and (submission.attempts or 0) >= max_attempts:
		frappe.throw(_("No attempts remaining for this problem."), frappe.ValidationError)

	parsed = _parse_value(answer) if isinstance(answer, str) else answer
	result = check_problem_answer(question_doc, qtype, parsed)

	submission.attempts = (submission.attempts or 0) + 1
	submission.last_attempt_on = now_datetime()

	history = _load_json(submission.answer_history, [])
	history.append(
		{
			"attempt": submission.attempts,
			"answer": parsed,
			"correct": bool(result["correct"]),
			"at": now_datetime().isoformat(),
		}
	)
	submission.answer_history = json.dumps(history, default=str)
	submission.answer = json.dumps(parsed, default=str)
	submission.is_correct = 1 if result["correct"] else 0
	submission.score = result["score"]
	submission.max_score = result["max_score"]
	submission.question_type = qtype
	submission.status = "Needs Manual Grading" if result["needs_manual_grading"] else "Auto Graded"

	hints = _hint_lines(question_doc)
	if not result["correct"] and hints:
		shown = min(submission.attempts - 1, len(hints) - 1)
		submission.hints_used = max(submission.hints_used or 0, shown + 1)
	else:
		shown = None

	submission.save(ignore_permissions=True)
	frappe.db.commit()

	feedback = None
	if result["correct"]:
		feedback = question_doc.correct_feedback or _("Correct!")
	elif question_doc.incorrect_feedback:
		feedback = question_doc.incorrect_feedback
	elif hints and shown is not None and shown >= len(hints) - 1:
		feedback = question_doc.final_feedback or _("No hints remaining.")

	return {
		"correct": result["correct"],
		"score": result["score"],
		"max_score": result["max_score"],
		"needs_manual_grading": result["needs_manual_grading"],
		"reason": result.get("reason"),
		"attempts_used": submission.attempts,
		"attempts_left": max(max_attempts - submission.attempts, 0) if max_attempts else -1,
		"feedback": feedback,
		"hint": hints[shown] if shown is not None and hints else None,
		"hint_index": shown,
		"hints_used": submission.hints_used,
		"hints_total": len(hints),
		"status": submission.status,
	}


@frappe.whitelist()
def grade_staff_problem(submission: str, score: float = 0, feedback: str = "") -> dict:
	"""Instructor grades a problem that needs manual grading."""
	sub = frappe.get_doc("LMS Problem Submission", submission)
	_require_grade_permission(sub.course)

	sub.score = float(score)
	sub.feedback = feedback
	sub.grader = frappe.session.user
	sub.status = "Graded"
	sub.is_correct = 1 if sub.max_score and float(score) >= float(sub.max_score) else 0
	sub.save(ignore_permissions=True)
	frappe.db.commit()
	return sub.as_dict()


@frappe.whitelist()
def get_pending_problems(course: str) -> list:
	"""Instructor queue of problems awaiting manual grading."""
	_require_grade_permission(course)
	return frappe.get_all(
		"LMS Problem Submission",
		filters={"course": course, "status": "Needs Manual Grading"},
		fields=[
			"name",
			"member",
			"lesson",
			"question",
			"question_type",
			"answer",
			"max_score",
			"last_attempt_on",
		],
		order_by="last_attempt_on asc",
		limit=200,
	)


@frappe.whitelist()
def get_problem_stats(course: str, lesson: str) -> list:
	"""Instructor stats per problem in a lesson (attempts, submissions, pass rate)."""
	_require_grade_permission(course)
	rows = frappe.get_all(
		"LMS Problem Submission",
		filters={"course": course, "lesson": lesson},
		fields=["question", "attempts", "is_correct", "status"],
		order_by="question asc",
	)
	aggregate = {}
	for row in rows:
		entry = aggregate.setdefault(
			row.question,
			{"question": row.question, "submissions": 0, "attempts": 0, "correct": 0, "pending": 0},
		)
		entry["submissions"] += 1
		entry["attempts"] += row.attempts or 0
		entry["correct"] += 1 if row.is_correct else 0
		entry["pending"] += 1 if row.status == "Needs Manual Grading" else 0
	return sorted(
		[
			{
				**entry,
				"pass_rate": round(entry["correct"] / entry["submissions"] * 100, 1)
				if entry["submissions"]
				else 0,
			}
			for entry in aggregate.values()
		],
		key=lambda item: item["question"],
	)


# ---------------------------------------------------------------------------
# Gradebook APIs
# ---------------------------------------------------------------------------


@frappe.whitelist()
def get_gradebook(course: str) -> dict:
	"""Instructor gradebook: every member's records and computed course grade."""
	_require_grade_permission(course)

	members = frappe.get_all(
		"LMS Enrollment", filters={"course": course}, pluck="member", order_by="member"
	)
	rows = []
	for member in members:
		grade = compute_course_grade(course, member, commit=False)
		records = frappe.get_all(
			"LMS Assignment Record",
			filters={"course": course, "member": member},
			fields=[
				"name",
				"assignment_type_title",
				"assignment_title",
				"score",
				"max_score",
				"percentage",
				"submission_status",
				"is_dropped",
				"source",
				"feedback",
				"submitted_on",
			],
			order_by="creation asc",
		)
		rows.append(
			{
				"member": member,
				"full_name": frappe.db.get_value("User", member, "full_name"),
				"percentage": grade["percentage"] if grade else None,
				"grade": grade["grade"] if grade else None,
				"is_pass": grade["is_pass"] if grade else None,
				"records": records,
			}
		)

	frappe.db.commit()
	return {
		"course": course,
		"grading_enabled": bool(frappe.db.get_value("LMS Course", course, "grading_enabled")),
		"rows": rows,
	}


@frappe.whitelist()
def get_member_grade(course: str) -> dict:
	"""The current member's own course grade summary."""
	user = frappe.session.user
	if user == "Guest":
		frappe.throw(_("Please login to continue."), frappe.AuthenticationError)
	_require_enrolled(course)

	course_doc = frappe.get_doc("LMS Course", course)
	result = compute_course_grade(course, user, commit=False)
	frappe.db.commit()

	payload = {
		"enabled": bool(course_doc.grading_enabled),
		"grace_period_minutes": course_doc.grace_period_minutes,
		"grade_bands": [
			{
				"min_percent": band.min_percent,
				"max_percent": band.max_percent,
				"grade": band.grade,
				"is_pass": band.is_pass,
			}
			for band in course_doc.get("grade_bands", [])
		],
	}
	if result:
		payload.update(
			{
				"percentage": result["percentage"],
				"grade": result["grade"],
				"is_pass": result["is_pass"],
				"categories": result["categories"],
			}
		)
	return payload


# ---------------------------------------------------------------------------
# Assignment record (gradebook row) management
# ---------------------------------------------------------------------------


@frappe.whitelist()
def save_assignment_record(course: str, member: str, record: str | dict = None) -> dict:
	"""Instructor creates or updates a single gradebook record."""
	_require_grade_permission(course)
	payload = _normalize_json_arg(record)

	name = payload.get("name")
	if name and frappe.db.exists("LMS Assignment Record", name):
		doc = frappe.get_doc("LMS Assignment Record", name)
		if doc.course != course or doc.member != member:
			frappe.throw(_("Record does not belong to this course and member."), frappe.PermissionError)
	else:
		doc = frappe.new_doc("LMS Assignment Record")
		doc.course = course
		doc.member = member

	for field in (
		"assignment_type",
		"assignment_type_title",
		"assignment_title",
		"source",
		"submission_status",
		"max_score",
		"score",
		"feedback",
		"submitted_on",
	):
		if field in payload and payload[field] is not None:
			doc.set(field, payload[field])

	doc.grader = frappe.session.user
	doc.save(ignore_permissions=True)
	frappe.db.commit()
	return doc.as_dict()


@frappe.whitelist()
def delete_assignment_record(name: str) -> dict:
	"""Instructor deletes a gradebook record."""
	doc = frappe.get_doc("LMS Assignment Record", name)
	_require_grade_permission(doc.course)
	doc.delete(ignore_permissions=True)
	frappe.db.commit()
	return {"ok": True}


# ---------------------------------------------------------------------------
# Grace period helper
# ---------------------------------------------------------------------------


@frappe.whitelist()
def get_submission_deadline(course: str, scheduled_on: str) -> dict:
	"""Effective deadline = scheduled deadline + course grace period (minutes)."""
	from frappe.utils.data import get_datetime

	grace = clean_int(frappe.db.get_value("LMS Course", course, "grace_period_minutes"))
	effective = None
	if scheduled_on:
		parsed = get_datetime(scheduled_on)
		if parsed:
			effective = add_to_date(parsed, minutes=grace)
	return {
		"scheduled_on": scheduled_on,
		"grace_period_minutes": grace,
		"effective_deadline": effective.isoformat() if effective else None,
	}


def apply_grace_period(datetime_value, minutes):
	"""Pure helper used by other modules to extend a deadline."""
	return add_to_date(datetime_value, minutes=minutes)
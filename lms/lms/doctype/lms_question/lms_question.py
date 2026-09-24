# Copyright (c) 2023, Frappe and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from lms.lms.utils import has_course_instructor_role, has_moderator_role

# Each LMS Question carries up to 10 option/correctness/explanation/possibility
# columns. Keep these lists as the single source of truth so any future change
# to cardinality touches one place.
QUESTION_OPTION_FIELDS = [f"option_{i}" for i in range(1, 11)]
QUESTION_CORRECTNESS_FIELDS = [f"is_correct_{i}" for i in range(1, 11)]
QUESTION_EXPLANATION_FIELDS = [f"explanation_{i}" for i in range(1, 11)]
QUESTION_POSSIBILITY_FIELDS = [f"possibility_{i}" for i in range(1, 11)]


class LMSQuestion(Document):
	def validate(self):
		validate_correct_answers(self)
		update_question_title(self)


def validate_correct_answers(question):
	if question.type in ("Choices", "Dropdown"):
		validate_duplicate_options(question)
		validate_minimum_options(question)
		validate_correct_options(question)
		if question.type == "Dropdown":
			validate_single_correct_option(question)
	elif question.type in ("User Input", "Text Input"):
		validate_possible_answer(question)
	elif question.type == "Numeric Input":
		validate_numeric_answer(question)
	elif question.type == "Multiple Select":
		validate_multiple_select(question)
	elif question.type == "Drag and Drop":
		validate_drag_drop_config(question)
	elif question.type == "Image Mapped Input":
		validate_image_map_config(question)
	elif question.type == "Math Expression Input":
		validate_math_config(question)
	# Blank Common Problem, Adaptive Hint Problem, Staff Graded Points,
	# Custom JavaScript, Custom Python and Circuit Schematic Builder are
	# config-staffed or scaffolded types and need no hard validation here.


def validate_duplicate_options(question):
	options = [question.get(f) for f in QUESTION_OPTION_FIELDS if question.get(f)]
	if len(set(options)) != len(options):
		frappe.throw(_("Duplicate options found for this question."))


def validate_correct_options(question):
	correct_options = get_correct_options(question)

	if len(correct_options) > 1:
		question.multiple = 1
	else:
		question.multiple = 0

	if not len(correct_options):
		frappe.throw(_("At least one option must be correct for this question."))


def validate_minimum_options(question):
	if question.type in ("Choices", "Dropdown", "Multiple Select") and (
		not question.option_1 or not question.option_2
	):
		frappe.throw(_("Minimum two options are required for multiple choice questions."))


def validate_single_correct_option(question):
	if len(get_correct_options(question)) > 1:
		frappe.throw(_("Dropdown questions can have only one correct option."))


def validate_numeric_answer(question):
	if question.answer is None or question.answer == "":
		frappe.throw(
			_("Add the expected answer for this numeric question: {0}").format(
				frappe.bold(question.question)
			)
		)

	try:
		float(question.answer)
	except (TypeError, ValueError):
		frappe.throw(_("The expected answer of a numeric question must be a number."))

	if question.tolerance is None or question.tolerance == "":
		question.tolerance = 0

	try:
		tolerance = float(question.tolerance)
	except (TypeError, ValueError):
		frappe.throw(_("The tolerance of a numeric question must be a number."))

	if tolerance < 0:
		frappe.throw(_("The tolerance of a numeric question cannot be negative."))


def validate_possible_answer(question):
	if not any(question.get(f) for f in QUESTION_POSSIBILITY_FIELDS):
		frappe.throw(
			_("Add at least one possible answer for this question: {0}").format(
				frappe.bold(question.question)
			)
		)


def update_question_title(question):
	if not question.is_new():
		question_rows = frappe.get_all("LMS Quiz Question", {"question": question.name}, pluck="name")

		for row in question_rows:
			frappe.db.set_value("LMS Quiz Question", row, "question_detail", question.question)


def get_correct_options(question):
	return [f for f in QUESTION_CORRECTNESS_FIELDS if question.get(f) == 1]


def validate_multiple_select(question):
	validate_duplicate_options(question)
	validate_minimum_options(question)

	correct = len(get_correct_options(question))
	if correct < 2:
		frappe.throw(_("Multiple Select questions require at least two correct options."))
	question.multiple = 1


def _load_question_config(question):
	import json

	if not question.config:
		return {}
	try:
		config = json.loads(question.config)
	except (TypeError, ValueError):
		frappe.throw(_("The Config (JSON) field contains invalid JSON."))
	return config or {}


def validate_drag_drop_config(question):
	config = _load_question_config(question)
	groups = config.get("groups") or []
	items = config.get("items") or []
	mapping = config.get("mapping") or {}

	if not groups:
		frappe.throw(_("Drag and Drop questions need at least one group in Config (JSON)."))

	group_ids = [g.get("id") for g in groups]
	if any(not g.get("id") or not g.get("name") for g in groups):
		frappe.throw(_("Each Drag and Drop group needs an id and a name."))

	if not items:
		frappe.throw(_("Drag and Drop questions need at least one item."))

	item_ids = [i.get("id") for i in items]
	if any(not i.get("id") or i.get("label") is None for i in items):
		frappe.throw(_("Each Drag and Drop item needs an id and a label."))

	if len(set(item_ids)) != len(item_ids):
		frappe.throw(_("Drag and Drop item ids must be unique."))

	for item_id in item_ids:
		target = mapping.get(item_id)
		if not target:
			frappe.throw(_("Every Drag and Drop item needs a target group in mapping."))
		if target not in group_ids:
			frappe.throw(_("Drag and Drop mapping must reference valid group ids."))


def validate_image_map_config(question):
	if not question.image:
		frappe.throw(_("Image Mapped Input questions require an image."))

	config = _load_question_config(question)
	regions = config.get("regions") or []
	correct = config.get("correct_region")

	if not regions or not correct:
		frappe.throw(
			_("Image Mapped Input questions need regions and a correct region id in Config (JSON).")
		)

	region_ids = [r.get("id") for r in regions]
	if correct not in region_ids:
		frappe.throw(_("The correct region must reference a configured region id."))

	for region in regions:
		if not region.get("id"):
			frappe.throw(_("Each Image Mapped Input region needs an id."))


def validate_math_config(question):
	config = _load_question_config(question)
	answers = config.get("answers") or []

	if not answers:
		frappe.throw(
			_("Math Expression Input questions need at least one accepted expression in Config (JSON).")
		)

	try:
		tolerance = float(config.get("tolerance", 0.001))
	except (TypeError, ValueError):
		frappe.throw(_("The math tolerance must be a number."))
	if tolerance < 0:
		frappe.throw(_("The math tolerance cannot be negative."))

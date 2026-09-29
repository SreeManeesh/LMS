"""Central service for automatic certificate issuance.

Every automatic certificate in the LMS is decided and written here. Controllers
only signal *that* a learner progressed (`Course Lesson.save_progress` enqueues
`check_and_issue_certificates`); they never decide whether a certificate is due,
never build a PDF and never decide idempotency. That keeps the four independent
certificate levels in one auditable place and keeps the completion path free of
certificate logic.

Design notes that matter:

* Idempotency is enforced by a unique index on `LMS Certificate.identity_key`
  (student + entity + certificate type + course/batch), not by a
  read-then-write existence check, so simultaneous background workers, retried
  jobs and repeated page refreshes all converge on a single certificate.
* The job is enqueued, never run inline, so a certificate failure can never fail
  a learner's completion. Failures are logged and retried a bounded number of
  times; a terminal failure leaves completion intact and is recoverable through
  the admin backfill API.
* Existing progress, grading, enrollment and File machinery is reused as-is. No
  parallel completion, hierarchy, gradebook or PDF subsystem is introduced.
"""

import frappe
from frappe.utils import format_date, get_url, now_datetime, nowdate

from lms.lms.doctype.lms_certificate.lms_certificate import (
	get_certificate_identity_key,
	get_default_certificate_template,
)

# Certificate type -> the LMS Settings / LMS Course toggle that gates it. Each
# level is read independently so switching one off cannot affect another.
LEVEL_TOGGLES = {
	"Course": "enable_course_certificates",
	"Chapter": "enable_chapter_certificates",
	"Lesson": "enable_lesson_certificates",
	"Unit": "enable_unit_certificates",
}

# Certificate type -> the per-type template field, so each level can reuse a
# different print format. Blank means "use the default certificate print format".
LEVEL_TEMPLATES = {
	"Course": "course_certificate_template",
	"Chapter": "chapter_certificate_template",
	"Lesson": "lesson_certificate_template",
	"Unit": "unit_certificate_template",
}

# Exactly the global settings this service reads. Listing them explicitly rather
# than asking for "*" keeps the cached read stable across Frappe versions and
# avoids pulling every LMS Settings column on each job.
GLOBAL_SETTING_FIELDS = sorted(
	{
		"enable_course_certificates",
		"enable_chapter_certificates",
		"enable_lesson_certificates",
		"enable_unit_certificates",
		"certificate_logo",
		"certificate_signature",
		"certificate_stamp",
	}
	| set(LEVEL_TEMPLATES.values())
)

# Bounded retry for transient database failures (deadlocks, DDL lock waits).
# Completion is never blocked by any of this.
MAX_ATTEMPTS = 3

PDF_OPTIONS = {
	"orientation": "Landscape",
	"page-size": "A4",
	"margin-top": "0mm",
	"margin-bottom": "0mm",
	"margin-left": "0mm",
	"margin-right": "0mm",
	"encoding": "UTF-8",
}

# Fallbacks mirror the existing certificate generator so an automated PDF looks
# like the one an admin already designed by hand. They are presentation defaults
# only - no company, person, title or identifier is hard-coded.
DEFAULT_BORDER_COLOR = "#14532D"
DEFAULT_ACCENT_COLOR = "#D4AF37"
DEFAULT_TEXT_COLOR = "#111827"


def check_and_issue_certificates(course, member, lesson=None, attempt=0):
	"""Background entry point. Never raises: completion must not depend on it."""
	try:
		return issue_due_certificates(course, member, lesson)
	except Exception:
		frappe.log_error(
			title="Certificate Automation",
			message=frappe.get_traceback(),
		)
		if attempt + 1 < MAX_ATTEMPTS:
			frappe.enqueue(
				check_and_issue_certificates,
				queue="default",
				course=course,
				member=member,
				lesson=lesson,
				attempt=attempt + 1,
				enqueue_after_commit=True,
				deduplicate=True,
			)


def issue_due_certificates(course, member, lesson=None):
	"""Issue every certificate this member has just earned. Idempotent.

	With a `lesson`, only the entities that this specific completion can have
	finished are considered. Without one, the whole course is swept, which is what
	makes this usable as a recovery path after a failed job.
	"""
	if not course or not member:
		return []
	if not frappe.db.exists("LMS Course", course):
		return []
	if not frappe.db.exists("LMS Enrollment", {"course": course, "member": member}):
		# Progress rows can outlive an enrollment; never certify a non-enrollee.
		return []

	settings = get_effective_certificate_settings(course)
	if not any(settings.get(toggle) for toggle in LEVEL_TOGGLES.values()):
		return []

	completed = get_completed_lessons(course, member)
	if not completed:
		return []

	if lesson:
		candidates = resolve_candidates(course, member, lesson, completed, settings)
	else:
		candidates = sweep_candidates(course, member, completed, settings)

	issued = []
	for candidate in candidates:
		certificate = issue_certificate(member, course, settings, **candidate)
		if certificate:
			issued.append(certificate)
	return issued


def get_effective_certificate_settings(course):
	"""Global LMS Settings merged with this course's overrides.

	The course only contributes when `override_certificate_settings` is on, so a
	course that never opted in always follows the global default.
	"""
	global_settings = (
		frappe.get_cached_value("LMS Settings", None, GLOBAL_SETTING_FIELDS, as_dict=True) or {}
	)
	settings = {
		"enable_course_certificates": bool(global_settings.get("enable_course_certificates")),
		"enable_chapter_certificates": bool(global_settings.get("enable_chapter_certificates")),
		"enable_lesson_certificates": bool(global_settings.get("enable_lesson_certificates")),
		"enable_unit_certificates": bool(global_settings.get("enable_unit_certificates")),
		"template": get_default_certificate_template(),
		"certificate_logo": global_settings.get("certificate_logo"),
		"certificate_signature": global_settings.get("certificate_signature"),
		"certificate_stamp": global_settings.get("certificate_stamp"),
	}
	for certificate_type, fieldname in LEVEL_TEMPLATES.items():
		settings[fieldname] = global_settings.get(fieldname)

	course_settings = frappe.db.get_value(
		"LMS Course",
		course,
		[
			"override_certificate_settings",
			"enable_course_certificates",
			"enable_chapter_certificates",
			"enable_lesson_certificates",
			"enable_unit_certificates",
			"certificate_logo",
			"certificate_signature",
			"certificate_stamp",
		]
		+ list(LEVEL_TEMPLATES.values()),
		as_dict=True,
	)
	if course_settings and course_settings.get("override_certificate_settings"):
		for certificate_type, toggle in LEVEL_TOGGLES.items():
			settings[toggle] = bool(course_settings.get(toggle))
		for asset in ("certificate_logo", "certificate_signature", "certificate_stamp"):
			if course_settings.get(asset):
				settings[asset] = course_settings.get(asset)
		for fieldname in LEVEL_TEMPLATES.values():
			if course_settings.get(fieldname):
				settings[fieldname] = course_settings.get(fieldname)

	return settings


def get_template_for_type(settings, certificate_type):
	"""The print format to render for one certificate level.

	Per-type template, then the course's override, then the default certificate
	print format. A blank choice anywhere falls through rather than producing a
	certificate with no template.
	"""
	return (
		settings.get(LEVEL_TEMPLATES.get(certificate_type, ""))
		or settings.get("template")
		or get_default_certificate_template()
	)


def get_completed_lessons(course, member):
	"""Lessons this member has completed, using the app's own progress rows."""
	return set(
		frappe.get_all(
			"LMS Course Progress",
			filters={"course": course, "member": member, "status": "Complete"},
			pluck="lesson",
		)
	)


def resolve_candidates(course, member, lesson, completed, settings):
	"""Work out which certificate entities the given lesson completed.

	Scoped to the touched lesson and its ancestors so a lesson save does not
	re-walk the whole course. `issue_all_due_certificates` performs the full
	sweep when recovery is required.
	"""
	candidates = []
	if not lesson or not frappe.db.exists("Course Lesson", lesson):
		return candidates

	lesson_doc = frappe.db.get_value(
		"Course Lesson", lesson, ["name", "title", "chapter", "parent_lesson"], as_dict=True
	)
	if not lesson_doc:
		return candidates

	chapter = get_lesson_chapter(lesson, lesson_doc.chapter)

	if lesson_doc.parent_lesson:
		# The saved lesson is a unit (a child lesson).
		if settings.get(LEVEL_TOGGLES["Unit"]):
			candidates.append(
				{
					"certificate_type": "Unit",
					"chapter": chapter,
					"lesson": lesson,
				}
			)
		# The unit's parent lesson is complete once every one of its units is.
		if settings.get(LEVEL_TOGGLES["Lesson"]) and is_lesson_complete(
			lesson_doc.parent_lesson, completed
		):
			candidates.append(
				{
					"certificate_type": "Lesson",
					"chapter": chapter,
					"lesson": lesson_doc.parent_lesson,
				}
			)
	elif settings.get(LEVEL_TOGGLES["Lesson"]) and is_lesson_complete(lesson, completed):
		candidates.append({"certificate_type": "Lesson", "chapter": chapter, "lesson": lesson})

	if settings.get(LEVEL_TOGGLES["Chapter"]) and chapter:
		for ancestor in get_chapter_ancestors(chapter):
			if is_chapter_complete(ancestor, completed):
				candidates.append({"certificate_type": "Chapter", "chapter": ancestor})

	if settings.get(LEVEL_TOGGLES["Course"]) and is_course_complete(course, member):
		candidates.append({"certificate_type": "Course"})

	return candidates


def get_lesson_chapter(lesson, fallback=None):
	"""The chapter a lesson currently sits in.

	The lesson's `Lesson Reference` child row is the authoritative link, because
	that is what is rewritten when a lesson is dragged to another chapter.
	`Course Lesson.chapter` is only set when the lesson is created and can be stale
	after a move, so it is used only as a fallback.
	"""
	if not lesson:
		return fallback
	chapter = frappe.db.get_value("Lesson Reference", {"lesson": lesson}, "parent")
	if chapter and frappe.db.exists("Course Chapter", chapter):
		return chapter
	return fallback


def is_course_complete(course, member):
	from lms.lms.utils import get_course_progress

	progress = get_course_progress(course, member)
	return progress is not None and progress >= 100


def is_lesson_complete(lesson, completed):
	"""A lesson holding units completes when all of its units are complete."""
	units = frappe.get_all("Course Lesson", filters={"parent_lesson": lesson}, pluck="name")
	if units:
		return set(units).issubset(completed)
	return lesson in completed


def get_chapter_ancestors(chapter):
	"""The chapter plus every parent chapter, nearest first. Cycle-safe."""
	ancestors = []
	current = chapter
	while current and current not in ancestors:
		ancestors.append(current)
		current = frappe.db.get_value("Course Chapter", current, "parent_chapter")
	return ancestors


def get_chapter_descendants(chapter):
	"""The chapter plus every nested sub-chapter. Cycle-safe."""
	descendants = [chapter]
	seen = {chapter}
	frontier = [chapter]
	while frontier:
		children = frappe.get_all(
			"Course Chapter", filters={"parent_chapter": ("in", frontier)}, pluck="name"
		)
		frontier = [child for child in children if child not in seen]
		seen.update(frontier)
		descendants.extend(frontier)
	return descendants


def get_chapter_lesson_names(chapter):
	"""Every lesson in a chapter, including lessons held by nested sub-chapters.

	`Course Chapter.lessons` is the `Lesson Reference` child table, so a chapter's
	lessons are its own child rows plus those of every nested sub-chapter. This is
	the same relationship `get_lesson_count` walks, so a chapter is complete
	exactly when the course-level completion maths says its lessons are.
	"""
	lessons = set()
	for chapter_name in get_chapter_descendants(chapter):
		lessons.update(
			frappe.get_all("Lesson Reference", filters={"parent": chapter_name}, pluck="lesson")
		)
	return lessons


def is_chapter_complete(chapter, completed):
	lessons = get_chapter_lesson_names(chapter)
	if not lessons:
		return False
	return lessons.issubset(completed)


def issue_certificate(
	member,
	course,
	settings,
	certificate_type,
	chapter=None,
	lesson=None,
	batch_name=None,
):
	"""Create one certificate if it does not exist yet, else return the existing one.

	The unique index on `identity_key` is the real guard: a concurrent worker that
	passes the lookup below can still lose the insert, and that loser returns the
	winner's certificate instead of raising. Callers therefore stay idempotent
	under retries, refreshes and simultaneous progress saves.
	"""
	identity_key = get_certificate_identity_key(
		member=member,
		course=course,
		batch_name=batch_name,
		certificate_type=certificate_type,
		chapter=chapter,
		lesson=lesson,
	)
	existing = get_certificate_by_identity(identity_key)
	if existing:
		return existing

	template = get_template_for_type(settings, certificate_type)
	if not template:
		frappe.log_error(
			title="Certificate Automation",
			message="No certificate print format is configured; skipping automatic issuance.",
		)
		return None

	certificate = frappe.get_doc(
		{
			"doctype": "LMS Certificate",
			"member": member,
			"course": course,
			"batch_name": batch_name,
			"certificate_type": certificate_type,
			"chapter": chapter,
			"lesson": lesson,
			"issue_date": nowdate(),
			"template": template,
			"published": 1,
		}
	)
	# Completion has already been verified by the progress rows this service read,
	# and the uniqueness guard is the index, so the interactive issuance criteria
	# and the friendly duplicate message are both skipped here.
	certificate.flags.skip_certification_criteria = True
	certificate.flags.skip_duplicate_certificate = True

	try:
		certificate.insert(ignore_permissions=True)
	except (frappe.UniqueValidationError, frappe.DuplicateEntryError):
		winner = get_certificate_by_identity(identity_key)
		if winner:
			return winner
		raise

	try:
		generate_certificate_pdf(certificate.name)
	except Exception:
		# The certificate itself is valid and must be kept; only the PDF failed.
		# A regeneration can rebuild it later.
		frappe.log_error(
			title="Certificate PDF Generation",
			message=frappe.get_traceback(),
		)

	return get_certificate_by_identity(identity_key)


def get_certificate_by_identity(identity_key):
	if not identity_key:
		return None
	return frappe.db.get_value(
		"LMS Certificate",
		{"identity_key": identity_key},
		["name", "certificate_id", "status", "certificate_type", "member", "course", "pdf"],
		as_dict=True,
	)


def issue_all_due_certificates(course, member=None):
	"""Full sweep for one course, used by the admin backfill and by tests.

	Unlike the per-lesson path this walks every lesson in the course, so it also
	repairs certificates missed by an earlier failed job.
	"""
	settings = get_effective_certificate_settings(course)
	if not any(settings.get(toggle) for toggle in LEVEL_TOGGLES.values()):
		return []

	if member:
		members = [member]
	else:
		members = frappe.get_all(
			"LMS Enrollment", filters={"course": course}, pluck="member"
		)

	issued = []
	for enrolled_member in members:
		if not frappe.db.exists(
			"LMS Enrollment", {"course": course, "member": enrolled_member}
		):
			continue
		completed = get_completed_lessons(course, enrolled_member)
		if not completed:
			continue
		for candidate in sweep_candidates(course, enrolled_member, completed, settings):
			certificate = issue_certificate(enrolled_member, course, settings, **candidate)
			if certificate:
				issued.append(certificate)
	return issued


def sweep_candidates(course, member, completed, settings):
	"""Every entity this member has completed, for the given course."""
	candidates = []
	chapter_names = frappe.get_all("Chapter Reference", filters={"parent": course}, pluck="chapter")

	if settings.get(LEVEL_TOGGLES["Chapter"]):
		for chapter in chapter_names:
			for ancestor in get_chapter_ancestors(chapter):
				if is_chapter_complete(ancestor, completed):
					candidates.append({"certificate_type": "Chapter", "chapter": ancestor})

	lesson_names = frappe.get_all(
		"Course Lesson", filters={"course": course}, fields=["name", "parent_lesson", "chapter"]
	)
	if settings.get(LEVEL_TOGGLES["Unit"]):
		for lesson_doc in lesson_names:
			if lesson_doc.parent_lesson and lesson_doc.name in completed:
				candidates.append(
					{
						"certificate_type": "Unit",
						"chapter": get_lesson_chapter(lesson_doc.name, lesson_doc.chapter),
						"lesson": lesson_doc.name,
					}
				)
	if settings.get(LEVEL_TOGGLES["Lesson"]):
		for lesson_doc in lesson_names:
			if not lesson_doc.parent_lesson and is_lesson_complete(lesson_doc.name, completed):
				candidates.append(
					{
						"certificate_type": "Lesson",
						"chapter": get_lesson_chapter(lesson_doc.name, lesson_doc.chapter),
						"lesson": lesson_doc.name,
					}
				)

	if settings.get(LEVEL_TOGGLES["Course"]) and is_course_complete(course, member):
		candidates.append({"certificate_type": "Course"})

	return candidates


def render_certificate_html(certificate, context=None, for_preview=False):
	"""Render the certificate's assigned Print Format with the placeholder context.

	The Print Format is the existing, already-customisable template mechanism, so
	automatic certificates honour whatever template a course selected instead of
	forcing a single hard-coded layout. A course with no usable template falls
	back to the LMS certificate generator.

	`for_preview` additionally lays the result out on a fixed A4 landscape page so
	the in-app preview has the same shape as the issued PDF.
	"""
	context = context or build_certificate_context(certificate)
	# A Print Format keeps its markup in the `html` column, not `template`, and
	# its styling in a separate `css` column. Both are needed: the Desk preview
	# applies that `css` itself, but this service hands a bare HTML string to
	# `get_pdf` and to the browser, so reading only `html` silently dropped every
	# layout rule a template author wrote.
	print_format = frappe.db.get_value(
		"Print Format", certificate.template, ["html", "css"], as_dict=True
	)
	if print_format and print_format.html:
		# safe_render=False matches how Frappe itself renders Print Formats. The
		# sandbox would make `frappe.db.get_value` / `frappe.get_all` - which
		# existing certificate layouts call to pull the member, course and
		# instructors - resolve to Undefined and break the whole render.
		body = frappe.render_template(print_format.html, context, safe_render=False)
		return wrap_certificate_html(body, print_format.css, for_preview=for_preview)
	return wrap_certificate_html(
		frappe.render_template(
			"templates/certificate_generator.html", context, is_path=True, safe_render=False
		),
		# The generator carries its own <style> block, so it needs no extra CSS.
		None,
		for_preview=for_preview,
	)


def wrap_certificate_html(body, css=None, for_preview=False):
	"""Put a rendered template into a document, restoring its `css` column.

	Without this a Print Format renders as unstyled markup: its classes such as
	`certificate-logo` go undefined, so a branding image falls back to its full
	natural pixel width and the whole layout drifts off the page.
	"""
	if not for_preview:
		return body
	# The issued PDF is A4 landscape with no margins, so the preview page is
	# declared in the same units and scaled down by the browser to fit its modal.
	# A fixed page box is what makes the preview's alignment predictable instead
	# of reflowing to whatever width the dialog happens to be.
	page_css = (
		"html,body{margin:0;padding:0;background:#fff;}"
		".certificate-page{box-sizing:border-box;width:297mm;min-height:210mm;"
		"padding:12mm;background:#fff;}"
		"img{max-width:100%;}"
	)
	# The template's own `css` has to go inside a <style> element. Emitted as raw
	# head text it is not parsed as CSS at all - the browser treats it as stray
	# text, moves it into the body and prints it on the certificate.
	return (
		"<!DOCTYPE html><html><head><meta charset='utf-8'>"
		f"<style>{page_css}\n{css or ''}</style>"
		"</head>"
		f"<body><div class='certificate-page'>{body}</div></body></html>"
	)


def build_certificate_context(certificate):
	"""Build the full render context, including the uppercase placeholder contract.

	`{{STUDENT_NAME}}`-style placeholders are supported by exposing every value
	under its uppercase name as well as the lowercase keys the built-in generator
	template uses. Every key is always present, so a template can never leak an
	unresolved `{{TOKEN}}` into the final PDF.
	"""
	from lms.lms.api import _certificate_image_url

	settings = get_effective_certificate_settings(certificate.course)

	student = frappe.db.get_value(
		"User", certificate.member, ["full_name", "name"], as_dict=True
	) or {}
	student_name = student.get("full_name") or certificate.member_name or certificate.member
	course_title = certificate.course_title or frappe.db.get_value(
		"LMS Course", certificate.course, "title"
	)
	chapter_title = certificate.chapter_title or (
		frappe.db.get_value("Course Chapter", certificate.chapter, "title")
		if certificate.chapter
		else ""
	)
	lesson_title = certificate.lesson_title or (
		frappe.db.get_value("Course Lesson", certificate.lesson, "title")
		if certificate.lesson
		else ""
	)

	organization = get_organization_name()
	evaluator = certificate.evaluator_name or get_evaluator_full_name(certificate.evaluator)
	instructor = get_evaluator_full_name(
		frappe.db.get_value("LMS Course", certificate.course, "evaluator")
	)
	completion_date = get_completion_date(certificate.course, certificate.member)
	issue_date = format_date(certificate.issue_date or nowdate(), "d MMMM, yyyy")
	completion_date_text = format_date(completion_date, "d MMMM, yyyy") if completion_date else ""
	verification_url = get_verification_url(certificate.certificate_id)

	logo = _certificate_image_url(settings.get("certificate_logo") or "")
	stamp = _certificate_image_url(settings.get("certificate_stamp") or "")
	signature = _certificate_image_url(settings.get("certificate_signature") or "")

	context = {
		# The document itself, so templates written against `doc.*` keep working,
		# plus `frappe` itself, which Print Formats already expect to call into.
		"doc": certificate,
		"frappe": frappe,
		# Keys used by templates/certificate_generator.html.
		"member_name": student_name,
		"course_title": course_title,
		"issue_date": issue_date,
		"logo": logo,
		"company_stamp": stamp,
		"company_stamp_name": organization,
		"border_color": DEFAULT_BORDER_COLOR,
		"accent_color": DEFAULT_ACCENT_COLOR,
		"text_color": DEFAULT_TEXT_COLOR,
		"signatory_name": evaluator or instructor or "",
		"signatory_designation": organization,
		# The documented placeholder contract.
		"STUDENT_NAME": student_name,
		"STUDENT_ID": student.get("name") or certificate.member or "",
		"COURSE_NAME": course_title or "",
		"CHAPTER_NAME": chapter_title or "",
		"UNIT_NAME": lesson_title if certificate.certificate_type == "Unit" else "",
		"LESSON_NAME": lesson_title if certificate.certificate_type == "Lesson" else "",
		"COMPLETION_DATE": completion_date_text,
		"ISSUE_DATE": issue_date,
		"CERTIFICATE_ID": certificate.certificate_id or "",
		"ORGANIZATION_NAME": organization,
		"CERTIFIED_BY": evaluator or instructor or "",
		"AUTHORIZED_BY": organization,
		"DESIGNATION": organization,
		"INSTRUCTOR_NAME": instructor or "",
		# Present but intentionally empty. Grades, scores and duration are not
		# modelled on LMS Certificate, and the LMS has several unrelated grading
		# sources (quiz scores, batch evaluations, ratings) with no single
		# authoritative one. Guessing a scale here would print a wrong number onto
		# a credential, so a template that needs them supplies its own text. The
		# placeholders still exist so such a template resolves cleanly.
		"GRADE": "",
		"SCORE": "",
		"DURATION": "",
		"VERIFICATION_URL": verification_url,
		"LOGO": logo,
		"SIGNATURE": signature,
		"STAMP": stamp,
		"QR_CODE": build_qr_code(verification_url),
	}
	return context


def get_evaluator_full_name(evaluator):
	"""Resolve a Course Evaluator link to the person's name.

	Both `LMS Certificate.evaluator` and `LMS Course.evaluator` are Links to the
	Course Evaluator child table. The link field is read explicitly rather than
	relying on that table's `autoname`, so this keeps working if the naming rule
	ever changes.
	"""
	if not evaluator:
		return ""
	user = frappe.db.get_value("Course Evaluator", evaluator, "evaluator") or evaluator
	return frappe.db.get_value("User", user, "full_name") or ""


def get_organization_name():
	"""Best-effort organization name; never invents one.

	`Company` is an ERPNext doctype and LMS installs without ERPNext, so the
	lookup is skipped unless the doctype is actually present. Website Settings is
	always available because it is part of Frappe.
	"""
	if frappe.db.exists("DocType", "Company"):
		try:
			name = frappe.db.get_value("Company", {"default": 1}, "company_name")
			if not name:
				name = frappe.db.get_value("Company", {}, "company_name")
			if name:
				return name
		except Exception:
			pass

	website_settings = frappe.db.get_singles_dict("Website Settings")
	return (
		website_settings.get("brand_name")
		or website_settings.get("company_name")
		or website_settings.get("site_name")
		or ""
	)


def get_completion_date(course, member):
	"""The date the learner finished the course, from the existing enrollment."""
	rows = frappe.get_all(
		"LMS Course Progress",
		filters={"course": course, "member": member, "status": "Complete"},
		fields=["modified"],
		order_by="modified desc",
		limit=1,
	)
	if not rows:
		return None
	return rows[0].modified.date() if rows[0].modified else None


def get_verification_url(certificate_id):
	if not certificate_id:
		return ""
	return get_url(f"/verify/certificate/{certificate_id}")


def build_qr_code(url):
	"""Inline QR for the verification URL, or "" when it cannot be produced.

	The `qrcode` package is optional in this app, so the certificate still renders
	without a QR block rather than failing generation.
	"""
	if not url:
		return ""
	try:
		import io

		import qrcode

		image = qrcode.make(url)
		buffer = io.BytesIO()
		image.save(buffer, format="PNG")
		import base64

		return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("utf-8")
	except Exception:
		return ""


def generate_certificate_pdf(certificate_name):
	"""Render and store the PDF on the certificate using Frappe's File storage.

	Regeneration replaces the previous file instead of piling up orphans, and keeps
	the same public certificate ID so links already distributed stay valid.
	"""
	from frappe.utils.file_manager import save_file
	from frappe.utils.pdf import get_pdf

	certificate = frappe.get_doc("LMS Certificate", certificate_name)
	html = render_certificate_html(certificate)
	pdf = get_pdf(html, PDF_OPTIONS)

	# Resolve the old files up front but delete them only once the replacement is
	# stored. Rendering, PDF conversion or upload can all fail, and this is the
	# recovery path for a certificate whose earlier generation failed, so it must
	# never be the thing that leaves a valid certificate pointing at a dead file.
	superseded = get_generated_file_names(certificate.name)

	# `df` is the attach field, which is what scopes `get_generated_file_names`
	# to this service's own output. No folder is passed: the file belongs to the
	# certificate document, not to a manually created folder.
	file = save_file(
		f"{certificate.certificate_id or certificate.name}.pdf",
		pdf,
		"LMS Certificate",
		certificate.name,
		is_private=1,
		df="pdf",
	)

	frappe.db.set_value(
		"LMS Certificate",
		certificate.name,
		{
			"pdf": file.file_url,
			"last_generated_on": now_datetime(),
			"regeneration_count": (certificate.regeneration_count or 0) + 1,
		},
	)

	for old_file in superseded:
		frappe.delete_doc("File", old_file, ignore_permissions=True, force=True)

	return file.file_url


def get_generated_file_names(certificate_name):
	"""Names of the PDFs this service previously generated for a certificate.

	Scoped to files attached to the `pdf` field, so a file an admin uploaded to
	the certificate for any other purpose is never a deletion candidate.
	"""
	return frappe.get_all(
		"File",
		filters={
			"attached_to_doctype": "LMS Certificate",
			"attached_to_name": certificate_name,
			"attached_to_field": "pdf",
		},
		pluck="name",
	)

"""API methods for the LMS."""

import base64
import json
import os
import re
import shutil
import stat
import xml.etree.ElementTree as ET
import zipfile
from datetime import timedelta
from xml.dom.minidom import parseString

import frappe
from frappe import _
from frappe.integrations.frappe_providers.frappecloud_billing import (
	current_site_info,
	is_fc_site,
)
from frappe.translate import get_all_translations
from frappe.utils import (
	add_days,
	cint,
	date_diff,
	escape_html,
	flt,
	format_date,
	get_datetime,
	get_time,
	getdate,
	now,
	nowdate,
	scrub,
)
from frappe.utils.html_utils import sanitize_html
from frappe.utils.response import Response
from pypika import functions as fn

from lms.lms.course_import_export import export_course_zip, import_course_zip
from lms.lms.doctype.course_lesson.course_lesson import (
	cleanup_lesson_backreferences,
	save_progress,
)
from lms.lms.utils import (
	LMS_ROLES,
	can_modify_batch,
	can_modify_course,
	get_batch_details,
	get_course_access,
	get_course_details,
	get_editorjs_blocks,
	get_evaluator,
	get_field_meta,
	get_instructors,
	get_lms_route,
	has_course_instructor_role,
	has_evaluator_role,
	has_full_course_access,
	has_lms_role,
	has_moderator_role,
)


@frappe.whitelist()
def get_user_info():
	if frappe.session.user == "Guest":
		return None

	user = frappe.db.get_value(
		"User",
		frappe.session.user,
		["name", "email", "enabled", "user_image", "full_name", "user_type", "username", "bio", "headline"],
		as_dict=1,
	)
	user["roles"] = frappe.get_roles(user.name)
	user.is_instructor = "Course Creator" in user.roles
	user.is_moderator = "Moderator" in user.roles
	user.is_evaluator = "Batch Evaluator" in user.roles
	user.is_system_manager = "System Manager" in user.roles
	user.is_admin_user = (
		user.is_instructor
		or user.is_moderator
		or user.is_evaluator
		or user.is_system_manager
	)
	user.is_student = not user.is_admin_user
	user.is_fc_site = is_fc_site()
	user.sitename = frappe.local.site
	user.developer_mode = frappe.conf.developer_mode
	if user.is_fc_site and user.is_system_manager:
		user.site_info = current_site_info()
	return user


@frappe.whitelist(allow_guest=True)
def get_translations():
	if frappe.session.user != "Guest":
		language = frappe.db.get_value("User", frappe.session.user, "language")
	else:
		language = frappe.db.get_single_value("System Settings", "language")
	return get_all_translations(language)


@frappe.whitelist()
def validate_billing_access(billing_type: str, name: str):
	doctype = "LMS Batch" if billing_type == "batch" else "LMS Course"
	access, message = verify_billing_access(doctype, name, billing_type)

	address = frappe.db.get_value(
		"Address",
		{"email_id": frappe.session.user},
		[
			"name",
			"address_title as billing_name",
			"address_line1",
			"address_line2",
			"city",
			"state",
			"country",
			"pincode",
			"phone",
		],
		as_dict=1,
	)

	payment_fields = get_payment_field_meta()
	address_fields = get_field_meta(
		"Address",
		[
			"address_line1",
			"address_line2",
			"city",
			"state",
			"country",
			"pincode",
			"phone",
		],
	)
	billing_field_meta = {**payment_fields, **address_fields}

	return {
		"access": access,
		"message": message,
		"address": address,
		"billing_field_meta": billing_field_meta,
	}


@frappe.whitelist()
def get_payment_field_meta():
	return get_field_meta(
		"LMS Payment",
		[
			"member",
			"billing_name",
			"source",
			"payment_for_document_type",
			"payment_for_document",
			"currency",
			"amount",
			"amount_with_gst",
			"original_amount",
			"discount_amount",
			"coupon",
			"coupon_code",
			"address",
			"gstin",
			"pan",
			"payment_id",
			"order_id",
			"member_consent",
		],
	)


def verify_billing_access(doctype, name, billing_type):
	access = True
	message = ""

	if frappe.session.user == "Guest":
		access = False
		message = _("Please login to continue with payment.")

	if access and billing_type not in ["course", "batch", "certificate"]:
		access = False
		message = _("Module is incorrect.")

	if access and not frappe.db.exists(doctype, name):
		access = False
		message = _("Module Name is incorrect or does not exist.")

	if access and billing_type == "course":
		membership = frappe.db.exists("LMS Enrollment", {"member": frappe.session.user, "course": name})
		if membership:
			# Paid and Featured courses: membership alone does not settle access —
			# an expired or missing payment means the course can be bought again
			# (renewal / upgrade). Fully active access blocks another purchase.
			if not get_course_access(name)["has_access"]:
				pass
			else:
				access = False
				message = _("You are already enrolled for this course.")

	elif access and billing_type == "batch":
		membership = frappe.db.exists("LMS Batch Enrollment", {"member": frappe.session.user, "batch": name})
		if membership:
			access = False
			message = _("You are already enrolled for this batch.")

		seat_count = frappe.get_cached_value("LMS Batch", name, "seat_count")
		number_of_students = frappe.db.count("LMS Batch Enrollment", {"batch": name})
		if seat_count <= number_of_students:
			access = False
			message = _("Batch is sold out.")

		start_date = frappe.get_cached_value("LMS Batch", name, "start_date")
		if start_date and date_diff(start_date, now()) < 0:
			access = False
			message = _("Batch has already started.")

	elif access and billing_type == "certificate":
		purchased_certificate = frappe.db.exists(
			"LMS Enrollment",
			{
				"course": name,
				"member": frappe.session.user,
				"purchased_certificate": 1,
			},
		)
		if purchased_certificate:
			access = False
			message = _("You have already purchased the certificate for this course.")

	return access, message


@frappe.whitelist(allow_guest=True)
def get_job_details(job: str):
	if not isinstance(job, str):
		frappe.throw(_("Job must be a string."))

	job_details = frappe.db.get_value(
		"Job Opportunity",
		job,
		[
			"job_title",
			"location",
			"country",
			"type",
			"work_mode",
			"company_name",
			"company_logo",
			"company_website",
			"name",
			"creation",
			"description",
			"owner",
		],
		as_dict=1,
	)

	if job_details:
		job_details.applicants = frappe.db.count("LMS Job Application", {"job": job})

	return job_details


@frappe.whitelist(allow_guest=True)
def get_own_assignment_submission(assignment: str):
	"""Name of the current user's submission for an assignment, if any.

	Mirrors the uniqueness rule enforced in LMS Assignment Submission.validate_duplicates,
	which keys on `member`. A permission-filtered lookup (frappe.client.get_value) keys on
	`owner` for students, so a submission created on the student's behalf reads back as
	absent and the client tries to insert a duplicate.

	Guest-allowed because the read-only assignment view renders on public lessons; a guest
	owns no submission, so this returns None and the client routes to a new submission.
	"""
	if not isinstance(assignment, str):
		frappe.throw(_("Assignment must be a string."))

	return frappe.db.get_value(
		"LMS Assignment Submission",
		{"assignment": assignment, "member": frappe.session.user},
		"name",
	)


@frappe.whitelist()
def get_application_users(user_names: list | str):
	# temp function workaround:reverting once upstream restores dotted-field JOINs in `frappe.client.get_list`
	if isinstance(user_names, str):
		user_names = json.loads(user_names)
	if not user_names:
		return []

	visible = frappe.get_list(
		"LMS Job Application",
		filters={"user": ["in", user_names]},
		fields=["user"],
		pluck="user",
	)
	visible_user_names = list(set(visible))
	if not visible_user_names:
		return []

	return frappe.get_all(
		"User",
		filters={"name": ["in", visible_user_names]},
		fields=["name", "user_image", "full_name", "email"],
	)


def sanitize_job_filters(filters, or_filters):
	ALLOWED_FILTERS = ("status", "type", "work_mode", "country")
	ALLOWED_OR_FILTERS = ("job_title", "company_name", "location")

	filters = {f: v for f, v in (filters or {}).items() if f in ALLOWED_FILTERS}
	or_filters = {f: v for f, v in (or_filters or {}).items() if f in ALLOWED_OR_FILTERS}

	if filters.get("status") == "Closed" and "Moderator" not in frappe.get_roles():
		filters["owner"] = frappe.session.user

	return filters, or_filters


@frappe.whitelist(allow_guest=True)
def get_job_opportunities(
	filters: dict = None,
	or_filters: dict = None,
	start: int = 0,
	page_length: int = 40,
	limit_start: int = None,
	limit_page_length: int = None,
):
	if limit_page_length is not None:
		page_length = cint(limit_page_length)
	if limit_start is not None:
		start = cint(limit_start)
	filters, or_filters = sanitize_job_filters(filters, or_filters)

	jobs = frappe.get_all(
		"Job Opportunity",
		filters=filters,
		or_filters=or_filters,
		fields=[
			"job_title",
			"location",
			"country",
			"type",
			"work_mode",
			"company_name",
			"company_logo",
			"name",
			"creation",
			"description",
		],
		start=start,
		page_length=page_length,
		order_by="creation desc",
	)

	for job in jobs:
		job.description = frappe.utils.strip_html_tags(job.description)
		job.applicants = frappe.db.count("LMS Job Application", {"job": job.name})
	return jobs


@frappe.whitelist(allow_guest=True)
def get_job_opportunities_count(filters: dict = None, or_filters: dict = None):
	filters, or_filters = sanitize_job_filters(filters, or_filters)
	return frappe.db.count("Job Opportunity", filters, or_filters)


@frappe.whitelist(allow_guest=True)
def get_chart_details():
	details = frappe._dict()
	details.enrollments = frappe.db.count("LMS Enrollment")
	details.courses = frappe.db.count(
		"LMS Course",
		{
			"published": 1,
			"upcoming": 0,
		},
	)
	details.users = frappe.db.count("User", {"enabled": 1, "name": ["not in", ("Administrator", "Guest")]})
	details.completions = frappe.db.count("LMS Enrollment", {"progress": ["like", "%100%"]})
	details.certifications = frappe.db.count("LMS Certificate", {"published": 1})
	return details


def get_file_info(file_url):
	"""Get file info for the given file URL."""
	file_info = frappe.db.get_value(
		"File", {"file_url": file_url}, ["file_name", "file_size", "file_url"], as_dict=1
	)
	return file_info


@frappe.whitelist(allow_guest=True)
def get_branding():
	"""Get branding details."""
	fields = ["app_name"]
	image_fields = ["banner_image", "footer_logo", "favicon", "app_logo"]
	fields = fields + image_fields
	settings = frappe._dict()

	for field in fields:
		value = frappe.get_cached_value("Website Settings", None, field)
		if field in image_fields and value:
			file_info = get_file_info(value)
			settings.update({field: json.loads(json.dumps(file_info))})
		else:
			settings.update({field: value})

	return settings


@frappe.whitelist()
def get_unsplash_photos(keyword: str = None):
	if keyword is not None and not isinstance(keyword, str):
		frappe.throw(_("Keyword must be a string."))

	from lms.unsplash import get_by_keyword, get_list

	if keyword:
		return get_by_keyword(keyword)

	# Cache only a non-empty result. get_value(generator=...) would store the
	# empty list an unconfigured site returns, so adding the access key later
	# would keep serving nothing until someone cleared the cache by hand.
	photos = frappe.cache().get_value("unsplash_photos")
	if not photos:
		photos = get_list()
		if photos:
			frappe.cache().set_value("unsplash_photos", photos)

	return photos


@frappe.whitelist()
def get_evaluator_details(evaluator: str):
	# Same rule as the writes: your own, or anyone's if you are a Moderator. A
	# role check alone let any Batch Evaluator read every other evaluator's
	# schedule, unavailability and calendar — the profile page's redirect is
	# client-side, so it stops nobody calling the endpoint directly.
	evaluator = enforce_evaluator_access(evaluator)

	# Reading must not write. Saving a Course Evaluator runs
	# CourseEvaluator.validate_evaluator_role, which *grants* the target the
	# Batch Evaluator role — and this endpoint is reached with whatever user the
	# profile page is showing. The record is created on the first write instead
	# (see get_owned_evaluator_doc), where it is a deliberate act.
	if frappe.db.exists("Course Evaluator", {"evaluator": evaluator}):
		doc = frappe.get_doc("Course Evaluator", evaluator)
	else:
		doc = frappe.new_doc("Course Evaluator")
		doc.evaluator = evaluator

	calendar = get_evaluator_calendar(evaluator)

	return {
		"slots": doc.as_dict(),
		"calendar": calendar.name if calendar else None,
		"is_authorized": calendar.authorization_code if calendar else None,
	}


def get_evaluator_calendar(evaluator: str):
	"""Read-only. Provisioning moved to ensure_evaluator_calendar: creating a
	Google Calendar document is a write, and this runs on a plain GET of the
	profile page."""
	return frappe.db.get_value(
		"Google Calendar", {"user": evaluator}, ["name", "authorization_code"], as_dict=1
	)


@frappe.whitelist()
def ensure_evaluator_calendar():
	"""Create the caller's own Google Calendar record, on demand.

	Batch Evaluators are portal users without create permission on Google
	Calendar (only System Manager / Desk User have it), so it is provisioned on
	their behalf — but only for themselves, and only when they ask for it by
	starting the authorisation flow.
	"""
	frappe.only_for(EVALUATOR_ROLES)
	user = frappe.session.user

	existing = frappe.db.get_value("Google Calendar", {"user": user}, "name")
	if existing:
		return existing

	calendar = frappe.new_doc("Google Calendar")
	calendar.update({"user": user, "calendar_name": user})
	frappe.db.savepoint("create_calendar")
	try:
		calendar.insert(ignore_permissions=True)
	except frappe.DuplicateEntryError:
		frappe.db.rollback(save_point="create_calendar")
		return frappe.db.get_value("Google Calendar", {"user": user}, "name")

	return calendar.name


EVALUATOR_ROLES = ["Batch Evaluator", "Moderator"]
EVALUATOR_SLOT_FIELDS = {"day", "start_time", "end_time"}
EVALUATOR_UNAVAILABILITY_FIELDS = {"unavailable_from", "unavailable_to"}
EVALUATOR_SLOT_DAYS = {
	"Monday",
	"Tuesday",
	"Wednesday",
	"Thursday",
	"Friday",
	"Saturday",
	"Sunday",
}


def validate_evaluator_name(evaluator: str) -> str:
	if not isinstance(evaluator, str) or not evaluator.strip():
		frappe.throw(_("Evaluator is required."))
	return evaluator.strip()


def enforce_evaluator_access(evaluator: str) -> str:
	"""View or edit your own availability; a Moderator may do either for anyone.

	Two gates, not one. The role check is what keeps non-evaluators out: with
	the ownership check alone, any authenticated user could name *themselves*
	and reach the write path, which provisions a Course Evaluator (and with it
	the Batch Evaluator role) with ignore_permissions.
	"""
	frappe.only_for(EVALUATOR_ROLES)
	evaluator = validate_evaluator_name(evaluator)

	if evaluator == frappe.session.user:
		return evaluator

	if "Moderator" in frappe.get_roles():
		return evaluator

	frappe.throw(_("You can only see or change your own availability."), frappe.PermissionError)


def get_owned_evaluator_doc(evaluator: str, create: bool = False):
	"""Resolve the caller's (or, for a Moderator, the target's) availability.

	`create` is only ever set by the one endpoint that means "this person is an
	evaluator now" — adding a slot — and only after that call's own arguments
	have been validated. Editing, deleting or setting unavailability on a record
	that does not exist is a mistake, not a reason to conjure one: saving a
	Course Evaluator grants the Batch Evaluator role, so creating on those paths
	handed out a role for a write that was then rejected.
	"""
	evaluator = enforce_evaluator_access(evaluator)

	if frappe.db.exists("Course Evaluator", evaluator):
		return frappe.get_doc("Course Evaluator", evaluator)

	if not create:
		frappe.throw(_("{0} has no availability set up yet.").format(evaluator), frappe.DoesNotExistError)

	if not frappe.db.exists("User", evaluator):
		frappe.throw(_("Evaluator {0} not found").format(evaluator), frappe.DoesNotExistError)

	doc = frappe.new_doc("Course Evaluator")
	doc.evaluator = evaluator
	# `autoname: field:evaluator` makes the evaluator the primary key, so a
	# concurrent first write is a duplicate rather than a second row.
	frappe.db.savepoint("create_evaluator")
	try:
		doc.insert(ignore_permissions=True)
	except frappe.DuplicateEntryError:
		frappe.db.rollback(save_point="create_evaluator")
		return frappe.get_doc("Course Evaluator", evaluator)

	return doc


def validate_slot_time(value: str) -> str:
	"""`get_time` raises a bare ValueError from dateutil on junk, which reaches
	the client as a 500 instead of a message."""
	if not isinstance(value, str) or not value.strip():
		frappe.throw(_("A time is required."))

	try:
		get_time(value.strip())
	except Exception:
		frappe.throw(_("{0} is not a valid time.").format(value))

	return value.strip()


def validate_unavailability_date(value: str | None) -> str | None:
	"""Clearing a date is legitimate; an unparseable one must not reach the
	Date column, where it fails at SQL time."""
	if value is None or (isinstance(value, str) and not value.strip()):
		return None

	if not isinstance(value, str):
		frappe.throw(_("A date is required."))

	try:
		getdate(value.strip())
	except Exception:
		frappe.throw(_("{0} is not a valid date.").format(value))

	return value.strip()


def get_owned_slot(doc, slot: str | int):
	"""Resolve a slot *within* the caller's own schedule.

	Looking the row up by name alone would let a valid actor point a write at
	someone else's row; the slot has to belong to the evaluator they passed.
	Evaluator Schedule rows are autoincrement-named, so the identifier arrives
	as a number from JSON — compare as strings rather than trusting the type.
	"""
	if slot is None or not str(slot).strip():
		frappe.throw(_("Slot is required."))

	for row in doc.schedule:
		if str(row.name) == str(slot).strip():
			return row

	frappe.throw(_("That slot does not belong to this evaluator."), frappe.PermissionError)


@frappe.whitelist()
def add_evaluator_slot(evaluator: str, day: str, start_time: str, end_time: str):
	if day not in EVALUATOR_SLOT_DAYS:
		frappe.throw(_("{0} is not a valid day.").format(day))

	start_time = validate_slot_time(start_time)
	end_time = validate_slot_time(end_time)

	# Validated first: this is the call that creates the record, and creating it
	# makes the target an evaluator.
	doc = get_owned_evaluator_doc(evaluator, create=True)

	doc.append("schedule", {"day": day, "start_time": start_time, "end_time": end_time})
	doc.save(ignore_permissions=True)
	return doc.schedule[-1].name


@frappe.whitelist()
def update_evaluator_slot(evaluator: str, slot: str | int, fieldname: str, value: str):
	doc = get_owned_evaluator_doc(evaluator)
	row = get_owned_slot(doc, slot)

	if fieldname not in EVALUATOR_SLOT_FIELDS:
		frappe.throw(_("{0} cannot be changed.").format(fieldname))

	if fieldname == "day":
		if value not in EVALUATOR_SLOT_DAYS:
			frappe.throw(_("{0} is not a valid day.").format(value))
	else:
		value = validate_slot_time(value)

	row.set(fieldname, value)
	doc.save(ignore_permissions=True)


@frappe.whitelist()
def delete_evaluator_slot(evaluator: str, slot: str | int):
	doc = get_owned_evaluator_doc(evaluator)
	row = get_owned_slot(doc, slot)

	doc.remove(row)
	doc.save(ignore_permissions=True)


@frappe.whitelist()
def set_evaluator_unavailability(evaluator: str, fieldname: str, value: str | None = None):
	doc = get_owned_evaluator_doc(evaluator)

	if fieldname not in EVALUATOR_UNAVAILABILITY_FIELDS:
		frappe.throw(_("{0} cannot be changed.").format(fieldname))

	doc.set(fieldname, validate_unavailability_date(value))
	doc.save(ignore_permissions=True)


@frappe.whitelist(allow_guest=True)
def get_certified_participants(
	filters: dict = None,
	start: int = 0,
	page_length: int = 40,
	limit_start: int = None,
	limit_page_length: int = None,
):
	if limit_page_length is not None:
		page_length = cint(limit_page_length)
	if limit_start is not None:
		start = cint(limit_start)
	query = get_certification_query(filters)
	query = query.orderby("issue_date", order=frappe.qb.desc).offset(start).limit(page_length)
	participants = query.run(as_dict=True)
	for participant in participants:
		details = get_certified_participant_details(participant.member)
		participant.update(details)
		participant.pop("member", None)

	return participants


def get_certified_participant_details(member: str):
	count = frappe.db.count("LMS Certificate", {"member": member})
	details = frappe.db.get_value(
		"User",
		member,
		["full_name", "user_image", "username", "creation", "headline", "open_to"],
		as_dict=1,
	)
	details["certificate_count"] = count
	details["certifications"] = frappe.db.get_all(
		"LMS Certificate",
		filters={"member": member, "published": 1},
		fields=["name", "course", "course_title", "batch_title", "issue_date"],
		order_by="issue_date desc",
	)
	return details


def get_certification_query(filters: dict = None):
	Certificate = frappe.qb.DocType("LMS Certificate")
	User = frappe.qb.DocType("User")

	query = (
		frappe.qb.from_(Certificate)
		.select(Certificate.member, fn.Max(Certificate.issue_date).as_("issue_date"))
		.join(User)
		.on(Certificate.member == User.name)
		.where(Certificate.published == 1)
		.where(User.enabled == 1)
		.groupby(Certificate.member)
	)

	if filters:
		for field, value in filters.items():
			if field == "category":
				query = query.where(
					Certificate.course_title.like(f"%{value}%") | Certificate.batch_title.like(f"%{value}%")
				)
			if field == "member_name":
				query = query.where(Certificate.member_name.like(value[1]))
			if field == "open_to_work":
				query = query.where(User.open_to == "Work")
			if field == "hiring":
				query = query.where(User.open_to == "Hiring")
	return query


@frappe.whitelist(allow_guest=True)
def get_count_of_certified_members(filters: dict = None):
	query = get_certification_query(filters)
	result = query.run(as_dict=True)
	return len(result) or 0


@frappe.whitelist(allow_guest=True)
def get_certification_categories():
	categories = []
	seen = set()
	docs = frappe.get_all(
		"LMS Certificate",
		filters={
			"published": 1,
		},
		fields=["course_title", "batch_title"],
	)

	for doc in docs:
		category = doc.course_title if doc.course_title else doc.batch_title
		if not category or category in seen:
			continue

		seen.add(category)
		categories.append({"label": category, "value": category})
	return categories


@frappe.whitelist()
def get_all_users():
	frappe.only_for(["Moderator", "Course Creator", "Batch Evaluator"])
	users = frappe.get_all(
		"User",
		{
			"enabled": 1,
		},
		["name", "full_name", "user_image"],
	)

	return {user.name: user for user in users}


@frappe.whitelist(allow_guest=True)
def get_sidebar_settings():
	lms_settings = frappe.get_single("LMS Settings")
	if frappe.session.user == "Guest" and not lms_settings.allow_guest_access:
		return []

	sidebar_items = frappe._dict()
	items = [
		"courses",
		"batches",
		"certifications",
		"jobs",
		"notifications",
		"programming_exercises",
	]
	for item in items:
		sidebar_items[item] = lms_settings.get(item)

	if len(lms_settings.sidebar_items):
		web_pages = frappe.get_all(
			"LMS Sidebar Item",
			{"parenttype": "LMS Settings", "parentfield": "sidebar_items"},
			["web_page", "route", "title as label", "icon", "name"],
		)
		for page in web_pages:
			page.to = page.route

		sidebar_items.web_pages = web_pages

	return sidebar_items


@frappe.whitelist()
def update_sidebar_item(webpage: str, icon: str):
	frappe.only_for("Moderator")
	filters = {
		"web_page": webpage,
		"parenttype": "LMS Settings",
		"parentfield": "sidebar_items",
		"parent": "LMS Settings",
	}

	if frappe.db.exists("LMS Sidebar Item", filters):
		frappe.db.set_value("LMS Sidebar Item", filters, "icon", icon)
	else:
		doc = frappe.new_doc("LMS Sidebar Item")
		doc.update(filters)
		doc.icon = icon
		doc.insert()


@frappe.whitelist()
def delete_sidebar_item(webpage: str):
	frappe.only_for("Moderator")
	return frappe.db.delete(
		"LMS Sidebar Item",
		{
			"web_page": webpage,
			"parenttype": "LMS Settings",
			"parentfield": "sidebar_items",
			"parent": "LMS Settings",
		},
	)


@frappe.whitelist()
def delete_lesson(lesson: str, chapter: str):
	course = frappe.db.get_value("Course Chapter", chapter, "course")
	if not can_modify_course(course):
		frappe.throw(_("You do not have permission to delete this lesson."), frappe.PermissionError)

	lessons = frappe.get_all(
		"Lesson Reference",
		{"parent": chapter},
		pluck="lesson",
		order_by="idx",
	)
	lessons.remove(lesson)
	frappe.db.delete("Lesson Reference", {"parent": chapter, "lesson": lesson})
	update_index(lessons, chapter)

	frappe.db.delete("LMS Course Progress", {"lesson": lesson})
	frappe.db.delete("LMS Video Watch Duration", {"lesson": lesson})

	# Discussion topics link to the lesson, so remove them (and their replies) first, else delete_doc raises LinkExistsError.
	topics = frappe.get_all(
		"Discussion Topic",
		{"reference_doctype": "Course Lesson", "reference_docname": lesson},
		pluck="name",
	)
	for topic in topics:
		frappe.db.delete("Discussion Reply", {"topic": topic})
		frappe.db.delete("Discussion Topic", topic)

	frappe.delete_doc("Course Lesson", lesson)


@frappe.whitelist()
def create_lesson(chapter: str, parent_lesson: str = None) -> str:
	"""Create a draft "Untitled lesson" or "Untitled unit" appended to the chapter, atomically via add_lesson()."""
	course = frappe.db.get_value("Course Chapter", chapter, "course")
	if not course:
		frappe.throw(_("Invalid chapter."))
	if not can_modify_course(course):
		frappe.throw(_("You do not have permission to add a lesson."), frappe.PermissionError)

	idx = frappe.db.count("Lesson Reference", {"parent": chapter}) + 1
	title = _("Untitled unit") if parent_lesson else _("Untitled lesson")
	return add_lesson(title, chapter, course, idx, parent_lesson=parent_lesson)


@frappe.whitelist()
def update_lesson_index(lesson: str, sourceChapter: str, targetChapter: str, idx: int):
	course = frappe.db.get_value("Course Chapter", sourceChapter, "course")
	if not can_modify_course(course):
		frappe.throw(_("You do not have permission to modify this lesson."), frappe.PermissionError)

	hasMoved = sourceChapter == targetChapter
	update_source_chapter(lesson, sourceChapter, idx, hasMoved)
	if not hasMoved:
		update_target_chapter(lesson, targetChapter, idx)


def update_source_chapter(lesson: str, chapter: str, idx: int, hasMoved: bool = False):
	lessons = frappe.get_all(
		"Lesson Reference",
		{
			"parent": chapter,
		},
		pluck="lesson",
		order_by="idx",
	)

	lessons.remove(lesson)
	if not hasMoved:
		frappe.db.delete("Lesson Reference", {"parent": chapter, "lesson": lesson})
	else:
		lessons.insert(idx, lesson)

	update_index(lessons, chapter)


def update_target_chapter(lesson: str, chapter: str, idx: int):
	lessons = frappe.get_all(
		"Lesson Reference",
		{
			"parent": chapter,
		},
		pluck="lesson",
		order_by="idx",
	)

	lessons.insert(idx, lesson)
	new_lesson_reference = frappe.new_doc("Lesson Reference")
	new_lesson_reference.update(
		{
			"lesson": lesson,
			"parent": chapter,
			"parenttype": "Course Chapter",
			"parentfield": "lessons",
		}
	)
	new_lesson_reference.insert()
	update_index(lessons, chapter)


def update_index(lessons: list, chapter: str):
	for row in lessons:
		frappe.db.set_value(
			"Lesson Reference", {"lesson": row, "parent": chapter}, "idx", lessons.index(row) + 1
		)


@frappe.whitelist()
def update_chapter_index(chapter: str, course: str, idx: int):
	"""Update the index of a chapter within a course"""

	if not can_modify_course(course):
		frappe.throw(_("You do not have permission to modify this chapter."), frappe.PermissionError)

	chapters = frappe.get_all(
		"Chapter Reference",
		{"parent": course},
		pluck="chapter",
		order_by="idx",
	)

	if chapter in chapters:
		chapters.remove(chapter)

	chapters.insert(idx, chapter)

	for i, chapter_name in enumerate(chapters):
		frappe.db.set_value("Chapter Reference", {"chapter": chapter_name, "parent": course}, "idx", i + 1)


@frappe.whitelist()
def get_members(start: int = 0, search: str = None, role: str = "All"):
	frappe.only_for(["Moderator"])

	lms_roles = ["Moderator", "Course Creator", "Batch Evaluator", "LMS Student"]
	if not isinstance(role, str) or role not in (["All"] + lms_roles):
		frappe.throw(_("Invalid role filter."), frappe.ValidationError)
	if search is not None and not isinstance(search, str):
		frappe.throw(_("Invalid search query."), frappe.ValidationError)

	filters = [
		["enabled", "=", 1],
		["name", "not in", ["Administrator", "Guest"]],
	]
	or_filters = {}

	if role != "All":
		role_users = frappe.get_all("Has Role", {"role": role, "parenttype": "User"}, pluck="parent")
		if not role_users:
			return []
		filters.append(["name", "in", role_users])

	if search:
		or_filters["full_name"] = ["like", f"%{search}%"]
		or_filters["email"] = ["like", f"%{search}%"]

	members = frappe.get_all(
		"User",
		filters=filters,
		fields=["name", "full_name", "user_image", "username", "last_active"],
		or_filters=or_filters,
		page_length=20,
		start=start,
	)

	for member in members:
		roles = frappe.get_all(
			"Has Role",
			{
				"parent": member.name,
				"parenttype": "User",
			},
			pluck="role",
		)
		member.roles = [role for role in lms_roles if role in roles]

	return members


def check_app_permission():
	"""Check if the user has permission to access the app."""
	if frappe.session.user == "Administrator":
		return True

	return has_lms_role()


@frappe.whitelist()
def save_evaluation_details(
	member: str,
	course: str,
	date_value: str,
	start_time: str,
	end_time: str,
	status: str,
	batch_name: str = None,
	rating: float = 0,
	summary: str = None,
):
	"""
	Save evaluation details for a member against a course.
	"""
	frappe.only_for(["Batch Evaluator", "Moderator"])
	assigned_evaluator = get_evaluator(course, batch_name)
	if not has_moderator_role() and frappe.session.user != assigned_evaluator:
		frappe.throw(
			_("You are not the assigned evaluator for this course and batch."),
			frappe.PermissionError,
		)
	evaluator = assigned_evaluator or frappe.session.user

	evaluation = frappe.db.exists("LMS Certificate Evaluation", {"member": member, "course": course})

	details = {
		"date": date_value,
		"start_time": start_time,
		"end_time": end_time,
		"status": status,
		"rating": rating / 5,
		"summary": summary,
		"batch_name": batch_name,
	}

	if evaluation:
		frappe.db.set_value("LMS Certificate Evaluation", evaluation, details)
		return evaluation
	else:
		doc = frappe.new_doc("LMS Certificate Evaluation")
		details.update(
			{
				"member": member,
				"course": course,
				"evaluator": evaluator,
			}
		)
		doc.update(details)
		doc.insert()
		return doc.name


@frappe.whitelist()
def save_certificate_details(
	member: str,
	issue_date: str,
	template: str,
	course: str = None,
	batch_name: str = None,
	expiry_date: str = None,
	published: bool = True,
):
	"""
	Save certificate details for a member against a course.
	"""
	frappe.only_for(["Batch Evaluator", "Moderator"])
	assigned_evaluator = get_evaluator(course, batch_name)
	if not has_moderator_role() and frappe.session.user != assigned_evaluator:
		frappe.throw(
			_("You are not the assigned evaluator for this course and batch."),
			frappe.PermissionError,
		)
	evaluator = assigned_evaluator or frappe.session.user

	certificate = frappe.db.exists("LMS Certificate", {"member": member, "course": course})

	details = {
		"published": published,
		"issue_date": issue_date,
		"expiry_date": expiry_date,
		"template": template,
		"batch_name": batch_name,
	}

	if certificate:
		frappe.db.set_value("LMS Certificate", certificate, details)
		return certificate
	else:
		doc = frappe.new_doc("LMS Certificate")
		details.update(
			{
				"member": member,
				"course": course,
				"evaluator": evaluator,
			}
		)
		doc.update(details)
		doc.insert()
		return doc.name


def _certificate_image_url(path):
	"""Inline site-relative images as data URIs so wkhtmltopdf never needs
	network access; absolute URLs pass through untouched."""
	if not path:
		return ""
	if path.startswith(("data:", "http://", "https://")):
		return path
	clean = path.split("?", 1)[0].split("#", 1)[0]
	abs_path = None
	if clean.startswith("/files/"):
		abs_path = os.path.join(frappe.local.site_path, "public", clean.lstrip("/"))
	elif clean.startswith("/assets/"):
		parts = clean.split("/")
		if len(parts) >= 4:
			abs_path = os.path.join(
				frappe.get_app_path(parts[2]), "public", "/".join(parts[3:])
			)
	if abs_path and os.path.exists(abs_path):
		import mimetypes

		mime = mimetypes.guess_type(abs_path)[0] or "image/png"
		with open(abs_path, "rb") as fp:
			data = base64.b64encode(fp.read()).decode("utf-8")
		return f"data:{mime};base64,{data}"
	return frappe.utils.get_url(clean)


@frappe.whitelist()
def generate_certificate_pdf(
	member_name: str,
	course: str = None,
	issue_date: str = None,
	logo: str = None,
	company_stamp: str = None,
	company_stamp_name: str = "",
	border_color: str = "#14532D",
	accent_color: str = "#D4AF37",
	text_color: str = "#111827",
	signatory_name: str = "",
	signatory_designation: str = "",
):
	"""
	Render a customized certificate PDF (base64) for the certificate generator.
	"""
	if not (
		has_moderator_role() or has_course_instructor_role() or has_evaluator_role()
	):
		frappe.throw(
			_("You do not have permission to generate certificates."),
			frappe.PermissionError,
		)

	member_name = (member_name or "").strip()
	if not member_name:
		frappe.throw(_("Recipient name is required."))

	course_title = course or ""
	if course:
		course_title = frappe.db.get_value("LMS Course", course, "title") or course

	member = _resolve_certificate_member(member_name)
	certificate_name, certificate_action = _publish_certificate(
		member, course, issue_date
	)

	website_settings = frappe.db.get_singles_dict("Website Settings")
	logo = _certificate_image_url(logo or website_settings.get("banner_image") or "")
	company_stamp = _certificate_image_url(company_stamp or "")

	issue_date = issue_date or frappe.utils.today()
	formatted_date = format_date(issue_date, "d MMMM, yyyy")

	html = frappe.render_template(
		"templates/certificate_generator.html",
		{
			"member_name": member_name,
			"course_title": course_title,
			"issue_date": formatted_date,
			"logo": logo,
			"company_stamp": company_stamp,
			"company_stamp_name": company_stamp_name or "",
			"border_color": border_color,
			"accent_color": accent_color,
			"text_color": text_color,
			"signatory_name": signatory_name,
			"signatory_designation": signatory_designation,
		},
		is_path=True,
	)

	pdf = frappe.utils.pdf.get_pdf(
		html,
		{
			"orientation": "Landscape",
			"page-size": "A4",
			"margin-top": "0mm",
			"margin-bottom": "0mm",
			"margin-left": "0mm",
			"margin-right": "0mm",
			"encoding": "UTF-8",
		},
	)

	return {
		"html": html,
		"pdf": base64.b64encode(pdf).decode("utf-8"),
		"certificate": certificate_name,
		"certificate_action": certificate_action,
	}


def _resolve_certificate_member(member_name: str) -> str:
	"""Find an enabled user matching the recipient name, or create one so the
	certificate can be published on the Certified Members page."""
	member = frappe.db.get_value(
		"User", {"full_name": member_name, "enabled": 1}, "name"
	)
	if not member and "@" in member_name:
		member = frappe.db.get_value("User", {"email": member_name}, "name")
	if member:
		return member

	domain = frappe.local.site or "lms.localhost"
	slug = frappe.scrub(member_name) or "member"
	email = f"{slug}@{domain}"
	index = 2
	while frappe.db.exists("User", email):
		email = f"{slug}{index}@{domain}"
		index += 1

	parts = member_name.split(" ", 1)
	user = frappe.get_doc(
		{
			"doctype": "User",
			"email": email,
			"first_name": parts[0],
			"last_name": parts[1].strip() if len(parts) > 1 else "",
			"enabled": 1,
		}
	)
	user.insert(ignore_permissions=True)
	user.add_roles("LMS Student")
	return user.name


def _publish_certificate(member: str, course: str, issue_date: str):
	"""Create (or refresh) a published LMS Certificate for the member so the
	generated certificate shows up under Certified Members."""
	template = (
		frappe.db.get_value(
			"Property Setter",
			{"doc_type": "LMS Certificate", "property": "default_print_format"},
			"value",
		)
		or frappe.db.get_value("Print Format", {"doc_type": "LMS Certificate"})
		or "Certificate"
	)

	cert_course = course or None

	issue_date = issue_date or frappe.utils.today()
	if cert_course:
		existing = frappe.db.get_value(
			"LMS Certificate", {"member": member, "course": cert_course}, "name"
		)
	else:
		existing = frappe.db.get_value(
			"LMS Certificate",
			{"member": member, "course": ["is", "not set"]},
			"name",
		)

	if existing:
		doc = frappe.get_doc("LMS Certificate", existing)
		doc.flags.skip_certification_criteria = True
		doc.issue_date = issue_date
		doc.published = 1
		doc.save(ignore_permissions=True)
		return existing, "updated"

	doc = frappe.get_doc(
		{
			"doctype": "LMS Certificate",
			"member": member,
			"member_name": frappe.db.get_value("User", member, "full_name"),
			"course": cert_course,
			"course_title": frappe.db.get_value("LMS Course", cert_course, "title"),
			"issue_date": issue_date,
			"published": 1,
			"template": template,
		}
	)
	doc.flags.skip_certification_criteria = True
	doc.save(ignore_permissions=True)
	return doc.name, "created"


@frappe.whitelist()
def delete_documents(doctype: str, documents: list):
	frappe.only_for("Moderator")
	meta = frappe.get_meta(doctype)
	non_lms_allowed = ["Payment Gateway", "Email Template"]
	if meta.module != "LMS" and doctype not in non_lms_allowed:
		frappe.throw(_("Deletion not allowed for {0}").format(doctype))
	for doc in documents:
		if not isinstance(doc, str) or not doc.strip():
			frappe.throw(_("Invalid document name"))
		frappe.delete_doc(doctype, doc)


@frappe.whitelist()
def get_payment_gateway_details(payment_gateway: str):
	frappe.only_for("Moderator")
	gateway = frappe.get_doc("Payment Gateway", payment_gateway)

	if gateway.gateway_controller is None:
		try:
			data = frappe.get_doc(f"{payment_gateway} Settings").as_dict()
			meta = frappe.get_meta(f"{payment_gateway} Settings").fields
			doctype = f"{payment_gateway} Settings"
			docname = f"{payment_gateway} Settings"
		except Exception:
			frappe.throw(_("{0} Settings not found").format(payment_gateway))
	else:
		try:
			data = frappe.get_doc(gateway.gateway_settings, gateway.gateway_controller).as_dict()
			meta = frappe.get_meta(gateway.gateway_settings).fields
			doctype = gateway.gateway_settings
			docname = gateway.gateway_controller
		except Exception:
			frappe.throw(_("{0} Settings not found").format(payment_gateway))

	gateway_fields = get_transformed_fields(meta, data)

	return {
		"fields": gateway_fields,
		"data": data,
		"doctype": doctype,
		"docname": docname,
	}


def get_transformed_fields(meta: list, data: dict = None):
	transformed_fields = []
	for row in meta:
		if row.fieldtype not in ["Column Break", "Section Break"]:
			if row.fieldtype in ["Attach", "Attach Image"]:
				fieldtype = "Upload"
				if data and data.get(row.fieldname):
					data[row.fieldname] = get_file_info(data.get(row.fieldname))
			elif row.fieldtype == "Check":
				fieldtype = "checkbox"
			else:
				fieldtype = row.fieldtype

			field = {
				"label": row.label,
				"name": row.fieldname,
				"type": fieldtype,
			}

			if row.reqd:
				field["reqd"] = 1

			if row.options:
				field["options"] = row.options

			if row.default:
				field["default"] = row.default

			if row.description:
				field["description"] = row.description

			transformed_fields.append(field)

	return transformed_fields


@frappe.whitelist()
def get_new_gateway_fields(doctype: str):
	frappe.only_for("Moderator")
	try:
		meta = frappe.get_meta(doctype).fields
	except Exception:
		frappe.throw(_("{0} not found").format(doctype))

	transformed_fields = get_transformed_fields(meta)

	return transformed_fields


@frappe.whitelist()
def get_announcements(batch: str):
	roles = frappe.get_roles()
	is_batch_student = frappe.db.exists(
		"LMS Batch Enrollment", {"batch": batch, "member": frappe.session.user}
	)
	is_admin = "Moderator" in roles or "Batch Evaluator" in roles

	if not (is_batch_student or is_admin):
		frappe.throw(
			_("You do not have permission to access announcements for this batch."), frappe.PermissionError
		)

	communications = frappe.get_all(
		"Communication",
		filters={
			"reference_doctype": "LMS Batch",
			"reference_name": batch,
		},
		fields=[
			"subject",
			"content",
			"recipients",
			"cc",
			"communication_date",
			"sender",
			"sender_full_name",
		],
		order_by="communication_date desc",
	)

	for communication in communications:
		communication.image = frappe.get_cached_value("User", communication.sender, "user_image")

	return communications


@frappe.whitelist()
def delete_course(course: str):
	if not can_modify_course(course):
		frappe.throw(_("You do not have permission to delete this course."), frappe.PermissionError)

	frappe.db.delete("LMS Enrollment", {"course": course})
	frappe.db.delete("LMS Course Progress", {"course": course})
	frappe.db.delete("LMS Video Watch Duration", {"course": course})
	frappe.db.delete("LMS Certificate", {"course": course})
	frappe.db.delete("LMS Certificate Request", {"course": course})
	frappe.db.delete("LMS Certificate Evaluation", {"course": course})
	frappe.db.delete("LMS Course Interest", {"course": course})
	frappe.db.delete("LMS Course Mentor Mapping", {"course": course})
	frappe.db.delete("Batch Course", {"course": course})
	frappe.db.delete("LMS Course Review", {"course": course})
	# This course may appear in another parent's child table (another course's related
	# list, a program's course list); remove those rows so the delete isn't blocked.
	frappe.db.delete("Related Courses", {"course": course})
	frappe.db.delete("LMS Program Course", {"course": course})
	# Preserve authored assessments and graded work — unlink from the course/lesson rather than delete.
	frappe.db.set_value("LMS Quiz", {"course": course}, {"course": None, "lesson": None})
	frappe.db.set_value("LMS Quiz Submission", {"course": course}, "course", None)
	frappe.db.set_value("LMS Assignment Submission", {"course": course}, {"course": None, "lesson": None})
	frappe.db.set_value("LMS Assignment", {"course": course}, "course", None)

	chapters = frappe.get_all("Course Chapter", {"course": course}, pluck="name")
	frappe.db.delete("Chapter Reference", {"parent": course})

	for chapter in chapters:
		lessons = frappe.get_all("Course Lesson", {"chapter": chapter}, pluck="name")

		frappe.db.delete("Lesson Reference", {"parent": chapter})

		for lesson in lessons:
			topics = frappe.get_all(
				"Discussion Topic",
				{"reference_doctype": "Course Lesson", "reference_docname": lesson},
				pluck="name",
			)

			for topic in topics:
				frappe.db.delete("Discussion Reply", {"topic": topic})
				frappe.db.delete("Discussion Topic", topic)

			frappe.delete_doc("Course Lesson", lesson)

	for chapter in chapters:
		frappe.delete_doc("Course Chapter", chapter)

	frappe.delete_doc("LMS Course", course)


@frappe.whitelist()
def delete_batch(batch: str):
	if not can_modify_batch(batch):
		frappe.throw(_("You do not have permission to delete this batch."), frappe.PermissionError)

	frappe.db.delete("LMS Batch Enrollment", {"batch": batch})
	frappe.db.delete("Batch Course", {"parent": batch, "parenttype": "LMS Batch"})
	frappe.db.delete("LMS Assessment", {"parent": batch, "parenttype": "LMS Batch"})
	frappe.db.delete("LMS Batch Timetable", {"parent": batch, "parenttype": "LMS Batch"})
	frappe.db.delete("LMS Batch Feedback", {"batch": batch})
	delete_batch_discussions(batch)
	frappe.db.delete("LMS Batch", batch)


def delete_batch_discussions(batch: str):
	topics = frappe.get_all(
		"Discussion Topic",
		{"reference_doctype": "LMS Batch", "reference_docname": batch},
		pluck="name",
	)

	for topic in topics:
		frappe.db.delete("Discussion Reply", {"topic": topic})
		frappe.db.delete("Discussion Topic", topic)


def give_discussions_permission():
	doctypes = ["Discussion Topic", "Discussion Reply"]
	roles = ["LMS Student", "Course Creator", "Moderator", "Batch Evaluator"]
	for doctype in doctypes:
		for role in roles:
			if not frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": role}):
				frappe.get_doc(
					{
						"doctype": "Custom DocPerm",
						"parent": doctype,
						"role": role,
						"read": 1,
						"write": 1,
						"create": 1,
						"delete": 1,
						"if_owner": 0 if role == "Moderator" else 1,
					}
				).save()


@frappe.whitelist()
def upsert_chapter(
	title: str, course: str, is_scorm_package: bool, scorm_package: dict = None, name: str = None, is_group: bool = False, parent_chapter: str = None
):
	if not isinstance(title, str):
		frappe.throw(_("title must be a string"))
	if not isinstance(course, str):
		frappe.throw(_("course must be a string"))
	if name is not None and not isinstance(name, str):
		frappe.throw(_("name must be a string"))

	if not can_modify_course(course):
		frappe.throw(_("You do not have permission to modify this chapter."), frappe.PermissionError)

	values = frappe._dict({"title": title, "course": course, "is_scorm_package": is_scorm_package, "is_group": int(is_group), "parent_chapter": parent_chapter})

	if is_scorm_package:
		scorm_package = frappe._dict(scorm_package or {})
		if not scorm_package.get("name"):
			frappe.throw(_("Please attach a SCORM package before saving this chapter."))
		extract_path = extract_package(course, title, scorm_package)

		values.update(
			{
				"scorm_package": scorm_package.name,
				"scorm_package_path": _scorm_url(extract_path),
				"manifest_file": _scorm_url(get_manifest_file(extract_path)),
				"launch_file": _scorm_url(get_launch_file(extract_path)),
			}
		)

	if name:
		chapter = frappe.get_doc("Course Chapter", name)
		chapter.update(values)
		chapter.save()
	else:
		chapter = frappe.new_doc("Course Chapter")
		chapter.update(values)
		chapter.save()

		# Link the new chapter into the outline here (was client-side frappe.client.insert in ChapterModal.vue, which didn't reliably persist on CI); keeps the Chapter Reference atomic with the chapter.
		course_doc = frappe.get_doc("LMS Course", course)
		course_doc.append("chapters", {"chapter": chapter.name})
		course_doc.save()

	if is_scorm_package and not len(chapter.lessons):
		add_lesson(title, chapter.name, course, 1)

	return chapter


def _scorm_url(abs_path: str) -> str:
	"""Map an extracted SCORM disk path (<site>/private/scorm/...) to the location-independent "/scorm/<course>/<title>/..." URL stored on Course Chapter — same shape legacy public chapters have, so no DB change."""
	rel = os.path.relpath(abs_path, frappe.get_site_path("private"))
	return "/" + rel.replace(os.sep, "/")


def _scorm_extract_path(course: str, title: str) -> str:
	"""Resolve the SCORM extraction dir, contained to this course's directory (an attacker-controlled chapter title must not traverse out → cross-course overwrite / same-origin stored XSS)."""
	scorm_root = os.path.realpath(frappe.get_site_path("private", "scorm"))
	course_root = os.path.realpath(frappe.get_site_path("private", "scorm", course))

	# The course segment must resolve strictly inside the scorm root, never the root itself (empty/"." course).
	if not course_root.startswith(scorm_root + os.sep):
		frappe.throw(_("Invalid course or chapter name"))

	# Must resolve strictly inside the course dir — a title of "."/""/"sub/.." collapses to course_root, whose rmtree would wipe every chapter.
	extract_path = os.path.realpath(os.path.join(course_root, title))
	if not extract_path.startswith(course_root + os.sep):
		frappe.throw(_("Invalid course or chapter name"))

	return extract_path


def extract_package(course: str, title: str, scorm_package: dict):
	package = frappe.get_doc("File", scorm_package.name)
	zip_path = package.get_full_path()
	extract_path = _scorm_extract_path(course, title)

	# Clear any previously extracted package so a re-upload doesn't leave stale files served (path confirmed under the course dir above).
	if os.path.exists(extract_path):
		shutil.rmtree(extract_path)

	with zipfile.ZipFile(zip_path, "r") as zf:
		dest = os.path.realpath(extract_path)
		for info in zf.infolist():
			# Reject symlink entries outright: a symlink + a path through it could escape the course dir once materialised.
			if stat.S_ISLNK(info.external_attr >> 16):
				frappe.throw(_("Invalid file path in package"))
			target = os.path.realpath(os.path.join(extract_path, info.filename))
			if not target.startswith(dest + os.sep) and target != dest:
				frappe.throw(_("Invalid file path in package"))
		zf.extractall(extract_path)

	return extract_path


def check_for_malicious_code(zip_path):
	suspicious_patterns = [
		# Unsafe inline JavaScript
		r'on(click|load|mouseover|error|submit|focus|blur|change|keyup|keydown|keypress|resize)=".*?"',  # Inline event handlers (e.g., onerror, onclick)
		r'<script.*?src=["\']http',  # External script tags
		r"eval\(",  # Usage of eval()
		r"Function\(",  # Usage of Function constructor
		r"(btoa|atob)\(",  # Base64 encoding/decoding
		# Dangerous XML patterns
		r"<!ENTITY",  # XXE-related
		r"<\?xml-stylesheet .*?>",  # External stylesheets in XML
	]

	with zipfile.ZipFile(zip_path, "r") as zf:
		for file_name in zf.namelist():
			if file_name.endswith((".html", ".js", ".xml")):
				with zf.open(file_name) as file:
					content = file.read().decode("utf-8", errors="ignore")
					for pattern in suspicious_patterns:
						if re.search(pattern, content):
							frappe.throw(_("Suspicious pattern found in {0}: {1}").format(file_name, pattern))


def get_manifest_file(extract_path: str):
	manifest_file = None
	for root, _dirs, files in os.walk(extract_path):
		for file in files:
			if file == "imsmanifest.xml":
				manifest_file = os.path.join(root, file)
				break
		if manifest_file:
			break
	return manifest_file


def get_launch_file(extract_path: str):
	launch_file = None
	manifest_file = get_manifest_file(extract_path)

	if manifest_file:
		with open(manifest_file) as file:
			data = file.read()
			dom = parseString(data)
			resource = dom.getElementsByTagName("resource")
			for res in resource:
				if (
					res.getAttribute("adlcp:scormtype") == "sco"
					or res.getAttribute("adlcp:scormType") == "sco"
				):
					launch_file = res.getAttribute("href")
					break

		if launch_file:
			launch_file = os.path.join(os.path.dirname(manifest_file), launch_file)

	return launch_file


def add_lesson(title: str, chapter: str, course: str, idx: int, parent_lesson: str = None):
	lesson = frappe.new_doc("Course Lesson")
	lesson.update(
		{
			"title": title,
			"chapter": chapter,
			"course": course,
			"parent_lesson": parent_lesson,
		}
	)
	lesson.insert()

	lesson_reference = frappe.new_doc("Lesson Reference")
	lesson_reference.update(
		{
			"lesson": lesson.name,
			"idx": idx,
			"parent": chapter,
			"parenttype": "Course Chapter",
			"parentfield": "lessons",
		}
	)
	lesson_reference.insert()

	return lesson.name


@frappe.whitelist()
def delete_chapter(chapter: str):
	course = frappe.db.get_value("Course Chapter", chapter, "course")
	if not can_modify_course(course):
		frappe.throw(_("You do not have permission to delete this chapter."), frappe.PermissionError)

	chapterInfo = frappe.db.get_value(
		"Course Chapter", chapter, ["is_scorm_package", "scorm_package_path"], as_dict=True
	)

	if chapterInfo.is_scorm_package:
		delete_scorm_package(chapterInfo.scorm_package_path)

	course = frappe.db.get_value("Chapter Reference", {"chapter": chapter}, "parent")

	# Clean up per-lesson dependants before the raw lesson delete below, else discussions/progress orphan at the deleted lessons.
	lessons = frappe.get_all("Course Lesson", {"chapter": chapter}, pluck="name")
	for lesson in lessons:
		topics = frappe.get_all(
			"Discussion Topic",
			{"reference_doctype": "Course Lesson", "reference_docname": lesson},
			pluck="name",
		)
		for topic in topics:
			frappe.db.delete("Discussion Reply", {"topic": topic})
			frappe.db.delete("Discussion Topic", topic)
		frappe.db.delete("LMS Course Progress", {"lesson": lesson})
		frappe.db.delete("LMS Video Watch Duration", {"lesson": lesson})
		# Raw db.delete below skips the controller's on_trash, so unlink back-references here.
		cleanup_lesson_backreferences(lesson)

	frappe.db.delete("Chapter Reference", {"chapter": chapter})
	frappe.db.delete("Lesson Reference", {"parent": chapter})
	frappe.db.delete("Course Lesson", {"chapter": chapter})
	frappe.db.delete("Course Chapter", chapter)

	# reset chapter reference index after deletion
	if course:
		chapters = frappe.get_all(
			"Chapter Reference", filters={"parent": course}, fields=["name"], order_by="idx asc"
		)

		i = 1
		for chapter in chapters:
			frappe.db.set_value("Chapter Reference", chapter.name, "idx", i)
			i += 1


def delete_scorm_package(scorm_package_path: str):
	scorm_package_path = frappe.get_site_path("public", scorm_package_path[1:])
	if os.path.exists(scorm_package_path):
		shutil.rmtree(scorm_package_path)


@frappe.whitelist()
def mark_lesson_progress(course: str, chapter_number: int, lesson_number: int):
	chapter_name = frappe.get_value("Chapter Reference", {"parent": course, "idx": chapter_number}, "chapter")
	lesson_name = frappe.get_value(
		"Lesson Reference", {"parent": chapter_name, "idx": lesson_number}, "lesson"
	)
	save_progress(lesson_name, course)


@frappe.whitelist()
def get_heatmap_data(member: str, base_days: int = 200):
	if not (has_course_instructor_role() or has_moderator_role() or has_evaluator_role()):
		frappe.throw(_("You do not have permission to access heatmap data."), frappe.PermissionError)

	base_date, start_date, number_of_days, days = calculate_date_ranges(base_days)
	date_count = initialize_date_count(days)

	lesson_completions, quiz_submissions, assignment_submissions = fetch_activity_data(member, start_date)
	count_dates(lesson_completions, date_count)
	count_dates(quiz_submissions, date_count)
	count_dates(assignment_submissions, date_count)

	heatmap_data, labels, total_activities, weeks = prepare_heatmap_data(
		start_date, number_of_days, date_count
	)

	return {
		"heatmap_data": heatmap_data,
		"labels": labels,
		"total_activities": total_activities,
		"weeks": weeks,
	}


def calculate_date_ranges(base_days: int):
	today = format_date(now(), "YYYY-MM-dd")
	day_today = get_datetime(today).strftime("%w")
	padding_end = 6 - cint(day_today)

	base_date = add_days(today, -base_days)
	day_of_base_date = cint(get_datetime(base_date).strftime("%w"))
	start_date = add_days(base_date, -day_of_base_date)
	number_of_days = base_days + day_of_base_date + padding_end
	days = [add_days(start_date, i) for i in range(number_of_days + 1)]

	return base_date, start_date, number_of_days, days


def initialize_date_count(days: list):
	return {format_date(day, "YYYY-MM-dd"): 0 for day in days}


def fetch_activity_data(member: str, start_date: str):
	lesson_completions = frappe.get_all(
		"LMS Course Progress",
		fields=["creation"],
		filters={"member": member, "creation": [">=", start_date], "status": "Complete"},
	)

	quiz_submissions = frappe.get_all(
		"LMS Quiz Submission",
		fields=["creation"],
		filters={"member": member, "creation": [">=", start_date]},
	)

	assignment_submissions = frappe.get_all(
		"LMS Assignment Submission",
		fields=["creation"],
		filters={"member": member, "creation": [">=", start_date]},
	)

	return lesson_completions, quiz_submissions, assignment_submissions


def count_dates(data: list, date_count: dict):
	for entry in data:
		date_value = format_date(entry.creation, "YYYY-MM-dd")
		if date_value in date_count:
			date_count[date_value] += 1


def prepare_heatmap_data(start_date: str, number_of_days: int, date_count: dict):
	days_of_week = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
	heatmap_data = {day: [] for day in days_of_week}
	week_count = -(number_of_days // -7)
	labels = [None] * week_count
	last_seen_month = None
	sorted_dates = sorted(date_count.keys())

	for date_value in sorted_dates:
		activity_count = date_count[date_value]
		day_of_week = get_datetime(date_value).strftime("%a")
		current_month = get_datetime(date_value).strftime("%b")
		column_index = get_week_difference(start_date, date_value)

		if 0 <= column_index < week_count:
			heatmap_data[day_of_week].append(
				{
					"date": date_value,
					"count": activity_count,
					"label": f"{activity_count} activities on {format_date(date_value, 'dd MMM')}",
				}
			)

			if last_seen_month != current_month:
				labels[column_index] = current_month
				last_seen_month = current_month

	for index, label in enumerate(labels):
		if not label:
			labels[index] = ""

	formatted_heatmap_data = [{"name": day, "data": heatmap_data[day]} for day in days_of_week]

	total_activities = sum(date_count.values())
	return formatted_heatmap_data, labels, total_activities, week_count


def get_week_difference(start_date: str, current_date: str) -> int:
	diff_in_days = date_diff(current_date, start_date)
	return diff_in_days // 7


@frappe.whitelist()
def get_notifications(filters: dict = None):
	filters = frappe._dict(filters or {})
	# Always scoped to the session user — no IDOR surface; only an optional read flag from the client is honoured.
	query_filters = {"for_user": frappe.session.user}
	if "read" in filters:
		query_filters["read"] = 1 if filters.read else 0

	notifications = frappe.get_all(
		"Notification Log",
		filters=query_filters,
		fields=["name", "subject", "from_user", "link", "read", "creation", "type"],
		order_by="creation desc",
		limit_page_length=50,
	)

	# Batch-fetch sender details in a single query instead of one per row.
	sender_names = list({n.from_user for n in notifications if n.from_user})
	senders = {}
	if sender_names:
		for sender in frappe.get_all(
			"User",
			filters={"name": ["in", sender_names]},
			fields=["name", "full_name", "user_image"],
		):
			senders[sender.name] = sender

	for notification in notifications:
		notification["from_user_details"] = senders.get(notification.from_user, {})

	return notifications


@frappe.whitelist(allow_guest=True)
def get_lms_settings():
	allowed_fields = [
		"allow_guest_access",
		"prevent_skipping_videos",
		"contact_us_email",
		"contact_us_url",
		"livecode_url",
		"disable_pwa",
		"allow_job_posting",
		"demo_data_present",
		"lesson_dwell_time",
		"enforce_video_completion",
		"enforce_quiz_completion",
		"enforce_assignment_completion",
	]

	settings = frappe._dict()
	for field in allowed_fields:
		settings[field] = frappe.get_cached_value("LMS Settings", None, field)

	settings["is_payments_app_installed"] = "payments" in frappe.get_installed_apps()

	return settings


@frappe.whitelist()
def cancel_evaluation(evaluation: dict):
	evaluation = frappe._dict(evaluation)
	if evaluation.member != frappe.session.user:
		frappe.throw(_("You do not have permission to cancel this evaluation."), frappe.PermissionError)

	if not frappe.db.exists(
		"LMS Certificate Request",
		{
			"name": evaluation.name,
			"member": frappe.session.user,
		},
	):
		frappe.throw(_("You do not have permission to cancel this evaluation."), frappe.PermissionError)

	frappe.db.set_value("LMS Certificate Request", evaluation.name, "status", "Cancelled")
	events = frappe.get_all(
		"Event Participants",
		{
			"email": evaluation.member,
		},
		["parent", "name"],
	)

	for event in events:
		info = frappe.db.get_value("Event", event.parent, ["starts_on", "subject"], as_dict=1)
		date_value = str(info.starts_on).split(" ")[0]

		if date_value == str(evaluation.date.format("YYYY-MM-DD")) and evaluation.member_name in info.subject:
			communication = frappe.db.get_value(
				"Communication",
				{"reference_doctype": "Event", "reference_name": event.parent},
				"name",
			)
			if communication:
				frappe.delete_doc("Communication", communication, ignore_permissions=True)

			frappe.delete_doc("Event Participants", event.name, ignore_permissions=True)
			frappe.delete_doc("Event", event.parent, ignore_permissions=True)


@frappe.whitelist()
def get_certification_details(course: str):
	membership = None
	filters = {"course": course, "member": frappe.session.user}

	if frappe.db.exists("LMS Enrollment", filters):
		membership = frappe.db.get_value(
			"LMS Enrollment",
			filters,
			["name", "purchased_certificate"],
			as_dict=1,
		)

	paid_certificate = frappe.db.get_value("LMS Course", course, "paid_certificate")
	course_type = frappe.db.get_value("LMS Course", course, "course_type")
	has_full_access = has_full_course_access(course)
	certificate = frappe.db.get_value(
		"LMS Certificate",
		{"member": frappe.session.user, "course": course},
		["name", "template"],
		as_dict=1,
	)

	return {
		"membership": membership,
		"paid_certificate": paid_certificate,
		"course_type": course_type,
		"has_full_access": has_full_access,
		"certificate": certificate,
	}


@frappe.whitelist()
def save_role(user: str, role: str, value: int):
	frappe.only_for("Moderator")
	if role not in LMS_ROLES:
		frappe.throw(_("You do not have permission to modify this role."), frappe.PermissionError)

	if role == "Batch Evaluator":
		return save_evaluator_role(user, value)

	if cint(value):
		if not frappe.db.exists("Has Role", {"parent": user, "role": role}):
			doc = frappe.new_doc("Has Role")
			doc.parent = user
			doc.parenttype = "User"
			doc.parentfield = "roles"
			doc.role = role
			doc.save(ignore_permissions=True)
	else:
		frappe.db.delete("Has Role", {"parent": user, "role": role})
	frappe.clear_cache(user=user)
	return True


def save_evaluator_role(user: str, value: int):
	frappe.only_for("Moderator")
	if cint(value):
		if not frappe.db.exists("Has Role", {"parent": user, "role": "Batch Evaluator"}):
			doc = frappe.new_doc("Has Role")
			doc.parent = user
			doc.parenttype = "User"
			doc.parentfield = "roles"
			doc.role = "Batch Evaluator"
			doc.save(ignore_permissions=True)
		if not frappe.db.exists("Course Evaluator", {"evaluator": user}):
			doc = frappe.new_doc("Course Evaluator")
			doc.evaluator = user
			frappe.db.savepoint("save_evaluator")
			try:
				doc.save(ignore_permissions=True)
			except frappe.DuplicateEntryError:
				# A concurrent request already created this evaluator; the primary key (autoname field:evaluator) guarantees uniqueness, so the row exists — nothing more to do.
				frappe.db.rollback(save_point="save_evaluator")
	else:
		frappe.db.delete("Has Role", {"parent": user, "role": "Batch Evaluator"})
		if frappe.db.exists("Course Evaluator", {"evaluator": user}):
			frappe.db.delete("Course Evaluator", {"evaluator": user})
	frappe.clear_cache(user=user)
	return True


@frappe.whitelist()
def delete_member(user: str):
	frappe.only_for("Moderator")
	if not isinstance(user, str):
		frappe.throw(_("user must be a string"))
	if user in ("Administrator", "Guest", frappe.session.user):
		frappe.throw(_("This user cannot be deleted."), frappe.PermissionError)
	if not frappe.db.exists("User", user):
		frappe.throw(_("User {0} does not exist.").format(user))
	frappe.delete_doc("User", user, ignore_permissions=True)
	frappe.clear_cache(user=user)
	return True


@frappe.whitelist()
def capture_user_persona(responses: str):
	frappe.only_for("System Manager")
	data = frappe.parse_json(responses)
	data = json.dumps(data)
	response = frappe.integrations.utils.make_post_request(
		"https://school.frappe.io/api/method/capture-persona",
		data={"response": data},
	)
	if response.get("message").get("name"):
		frappe.db.set_single_value("LMS Settings", "persona_captured", True)
	return response


@frappe.whitelist()
def get_meta_info(type: str, route: str):
	if frappe.db.exists("Website Meta Tag", {"parent": f"{type}/{route}"}):
		meta_tags = frappe.get_all(
			"Website Meta Tag",
			{
				"parent": f"{type}/{route}",
			},
			["name", "key", "value"],
		)

		return meta_tags

	return []


@frappe.whitelist()
def update_meta_info(meta_type: str, route: str, meta_tags: list):
	frappe.only_for(["Course Creator", "Batch Evaluator", "Moderator"])
	validate_meta_data_permissions(meta_type)
	validate_meta_tags(meta_tags)

	parent_name = f"{meta_type}/{route}"
	for tag in meta_tags:
		existing_tag = frappe.db.exists(
			"Website Meta Tag",
			{
				"parent": parent_name,
				"parenttype": "Website Route Meta",
				"parentfield": "meta_tags",
				"key": tag["key"],
			},
		)
		if existing_tag:
			if not tag.get("value"):
				frappe.db.delete("Website Meta Tag", existing_tag)
				continue
			frappe.db.set_value("Website Meta Tag", existing_tag, "value", tag["value"])
		elif tag.get("value"):
			tag_properties = {
				"parent": parent_name,
				"parenttype": "Website Route Meta",
				"parentfield": "meta_tags",
				"key": tag["key"],
				"value": tag["value"],
			}

			parent_exists = frappe.db.exists("Website Route Meta", parent_name)
			if not parent_exists:
				create_meta(parent_name, tag_properties)
			else:
				create_meta_tag(tag_properties)


def validate_meta_tags(meta_tags: list):
	if not isinstance(meta_tags, list):
		frappe.throw(_("Meta tags should be a list."))
	for tag in meta_tags:
		if tag.get("value"):
			tag["value"] = frappe.utils.strip_html_tags(str(tag["value"]))


def create_meta(parent_name: str, tag_properties: dict):
	route_meta = frappe.new_doc("Website Route Meta")
	route_meta.update(
		{
			"__newname": parent_name,
		}
	)
	route_meta.append("meta_tags", tag_properties)
	route_meta.insert()


def create_meta_tag(tag_properties: dict):
	new_tag = frappe.new_doc("Website Meta Tag")
	new_tag.update(tag_properties)
	new_tag.insert()


def validate_meta_data_permissions(meta_type: str):
	roles = frappe.get_roles()

	if meta_type == "courses":
		if not ("Course Creator" in roles or "Moderator" in roles):
			frappe.throw(_("You do not have permission to update meta tags."))

	elif meta_type == "batches":
		if not ("Batch Evaluator" in roles or "Moderator" in roles):
			frappe.throw(_("You do not have permission to update meta tags."))


@frappe.whitelist()
def create_programming_exercise_submission(exercise: str, submission: str, code: str, test_cases: list):
	frappe.only_for(["Moderator", "Course Creator", "Batch Evaluator"])
	if submission == "new":
		return make_new_exercise_submission(exercise, code, test_cases)
	else:
		update_exercise_submission(submission, code, test_cases)


def make_new_exercise_submission(exercise: str, code: str, test_cases: list):
	submission = frappe.new_doc("LMS Programming Exercise Submission")
	submission.exercise = exercise
	submission.member = frappe.session.user
	submission.code = code

	for test_case in test_cases:
		submission.append(
			"test_cases",
			{
				"input": test_case.get("input"),
				"output": test_case.get("output"),
				"expected_output": test_case.get("expected_output"),
				"status": test_case.get("status", test_case.get("status", "Failed")),
			},
		)

	submission.status = get_exercise_status(test_cases)
	submission.insert()
	return submission.name


def update_exercise_submission(submission: str, code: str, test_cases: list):
	member = frappe.db.get_value("LMS Programming Exercise Submission", submission, "member")
	if member != frappe.session.user:
		frappe.throw(_("You do not have permission to update this submission."), frappe.PermissionError)

	update_test_cases(test_cases, submission)
	status = get_exercise_status(test_cases)
	frappe.db.set_value("LMS Programming Exercise Submission", submission, {"status": status, "code": code})


def get_exercise_status(test_cases: list):
	if not test_cases:
		return "Failed"

	if all(row.get("status", "Failed") == "Passed" for row in test_cases):
		return "Passed"
	else:
		return "Failed"


def update_test_cases(test_cases: list, submission: str):
	frappe.db.delete("LMS Test Case Submission", {"parent": submission})
	for row in test_cases:
		test_case = frappe.new_doc("LMS Test Case Submission")
		test_case.update(
			{
				"parent": submission,
				"parenttype": "LMS Programming Exercise Submission",
				"parentfield": "test_cases",
				"input": row.get("input"),
				"output": row.get("output"),
				"expected_output": row.get("expected_output"),
				"status": row.get("status", "Failed"),
			}
		)
		test_case.insert()


@frappe.whitelist()
def track_video_watch_duration(lesson: str, videos: list):
	"""
	Track the watch duration of videos in a lesson.
	"""
	from lms.lms.permissions import can_access_lesson

	if not isinstance(lesson, str):
		frappe.throw(_("Lesson must be a string."))

	if not can_access_lesson(lesson):
		frappe.throw(_("You do not have access to this lesson."), frappe.PermissionError)

	if not isinstance(videos, list):
		videos = json.loads(videos)

	for video in videos:
		filters = {
			"lesson": lesson,
			"source": video.get("source"),
			"member": frappe.session.user,
		}
		existing_record = frappe.db.get_value(
			"LMS Video Watch Duration", filters, ["name", "watch_time"], as_dict=True
		)
		if existing_record and flt(existing_record.watch_time) < flt(video.get("watch_time")):
			frappe.db.set_value(
				"LMS Video Watch Duration",
				filters,
				"watch_time",
				video.get("watch_time"),
			)
		elif not existing_record:
			track_new_watch_time(lesson, video)


def track_new_watch_time(lesson: str, video: dict):
	doc = frappe.new_doc("LMS Video Watch Duration")
	doc.lesson = lesson
	doc.source = video.get("source")
	doc.watch_time = video.get("watch_time")
	doc.member = frappe.session.user
	doc.save()


@frappe.whitelist()
def get_course_progress_distribution(course: str):
	if not can_modify_course(course):
		frappe.throw(
			_("You do not have permission to access this course's progress data."), frappe.PermissionError
		)

	all_progress = frappe.get_all(
		"LMS Enrollment",
		{
			"course": course,
		},
		pluck="progress",
	)

	average_progress = get_average_course_progress(all_progress)
	progress_distribution = get_progress_distribution(all_progress)

	return {
		"average_progress": average_progress,
		"progress_distribution": progress_distribution,
	}


def get_average_course_progress(progress_list: list):
	if not progress_list:
		return 0
	average_progress = sum(progress_list) / len(progress_list)
	return flt(average_progress, frappe.get_system_settings("float_precision") or 3)


def get_progress_distribution(progressList: list):
	distribution = [
		{
			"name": "Just Started (0-30%)",
			"value": len([p for p in progressList if 0 <= p < 30]),
		},
		{
			"name": "In Progress (30-60%)",
			"value": len([p for p in progressList if 30 <= p < 60]),
		},
		{
			"name": "Advanced (60-99%)",
			"value": len([p for p in progressList if 60 <= p < 100]),
		},
		{
			"name": "Completed (100%)",
			"value": len([p for p in progressList if p == 100]),
		},
	]

	return distribution


@frappe.whitelist(allow_guest=True)
def get_pwa_manifest():
	title = frappe.db.get_single_value("Website Settings", "app_name") or "Proteccio Data"
	banner_image = frappe.db.get_single_value("Website Settings", "banner_image")

	manifest = {
		"name": title,
		"short_name": title,
		"description": "Easy to use, 100% open source Learning Management System",
		"start_url": get_lms_route(),
		"icons": [
			{
				"src": banner_image or "/assets/lms/frontend/manifest/manifest-icon-192.maskable.png",
				"sizes": "192x192",
				"type": "image/png",
				"purpose": "maskable any",
			}
		],
	}

	return Response(json.dumps(manifest), status=200, content_type="application/manifest+json")


@frappe.whitelist()
def get_profile_details(username: str):
	if not isinstance(username, str) or not username.strip():
		frappe.throw(_("Username is required."))
	username = username.strip()

	details = frappe.db.get_value(
		"User",
		{"username": username},
		[
			"first_name",
			"last_name",
			"full_name",
			"name",
			"username",
			"user_image",
			"bio",
			"headline",
			"language",
			"cover_image",
			"open_to",
			"linkedin",
			"github",
			"twitter",
		],
		as_dict=True,
	)
	# Every user created through the LMS picks up `LMS Student` from the
	# before_insert hook, but users made in Desk, by Data Import or by another
	# app do not — they must still be able to open their own profile. Viewing
	# anyone else's still requires an LMS role, and that refusal comes before
	# the not-found check so a caller without one can't use the difference
	# between the two errors to enumerate usernames.
	is_own_profile = bool(details) and details.name == frappe.session.user
	if not is_own_profile and not has_lms_role():
		frappe.throw(
			_("User does not have permission to access this user's profile details."), frappe.PermissionError
		)

	if not details:
		frappe.throw(_("User {0} not found").format(username), frappe.DoesNotExistError)

	roles = frappe.get_roles(details.name)
	if not is_own_profile and not has_moderator_role():
		roles = [role for role in roles if role in LMS_ROLES]
	details.roles = roles
	return details


@frappe.whitelist()
def get_streak_info():
	all_dates = fetch_activity_dates(frappe.session.user)
	streak, longest_streak = calculate_streaks(all_dates)
	current_streak = calculate_current_streak(all_dates, streak)

	return {
		"current_streak": current_streak,
		"longest_streak": longest_streak,
	}


def fetch_activity_dates(user: str):
	doctypes = [
		"LMS Course Progress",
		"LMS Quiz Submission",
		"LMS Assignment Submission",
		"LMS Programming Exercise Submission",
	]

	all_dates = []
	for dt in doctypes:
		all_dates.extend(frappe.get_all(dt, {"member": user}, pluck="creation"))

	return sorted({d.date() if hasattr(d, "date") else d for d in all_dates})


def calculate_streaks(all_dates: list):
	streak = 0
	longest_streak = 0
	prev_day = None

	for d in all_dates:
		if d.weekday() in (5, 6):
			continue

		if prev_day:
			expected = prev_day + timedelta(days=1)
			while expected.weekday() in (5, 6):
				expected += timedelta(days=1)

			streak = streak + 1 if d == expected else 1
		else:
			streak = 1

		longest_streak = max(longest_streak, streak)
		prev_day = d

	return streak, longest_streak


def calculate_current_streak(all_dates: list, streak: int):
	if not all_dates:
		return 0

	last_date = all_dates[-1]
	today = getdate()

	ref_day = today
	while ref_day.weekday() in (5, 6):
		ref_day -= timedelta(days=1)

	if last_date == ref_day or last_date == ref_day - timedelta(days=1):
		return streak
	return 0


@frappe.whitelist()
def get_my_live_classes():
	my_live_classes = []

	batches = frappe.get_all(
		"LMS Batch Enrollment",
		{
			"member": frappe.session.user,
		},
		order_by="creation desc",
		pluck="batch",
	)

	live_class_details = frappe.get_all(
		"LMS Live Class",
		filters={
			"date": [">=", getdate()],
			"batch_name": ["in", batches],
		},
		fields=[
			"name",
			"title",
			"description",
			"time",
			"date",
			"duration",
			"attendees",
			"start_url",
			"join_url",
			"owner",
		],
		limit=2,
		order_by="date",
	)

	if len(live_class_details):
		for live_class in live_class_details:
			live_class.course_title = frappe.db.get_value("LMS Course", live_class.course, "title")

			my_live_classes.append(live_class)

	return my_live_classes


@frappe.whitelist()
def get_created_courses():
	created_courses = []
	roles = frappe.get_roles()

	CourseInstructor = frappe.qb.DocType("Course Instructor")
	Course = frappe.qb.DocType("LMS Course")

	base_query = (
		frappe.qb.from_(CourseInstructor)
		.join(Course)
		.on(CourseInstructor.parent == Course.name)
		.select(Course.name)
		.orderby(Course.published_on, order=frappe.qb.desc)
		.limit(3)
	)

	query = base_query.where(CourseInstructor.instructor == frappe.session.user)
	results = query.run(as_dict=True)

	if not len(results) and ("Moderator" in roles):
		results = base_query.run(as_dict=True)

	courses = [row["name"] for row in results]
	for course in courses:
		course_details = get_course_details(course)
		created_courses.append(course_details)

	return created_courses


@frappe.whitelist()
def get_created_batches():
	created_batches = []

	CourseInstructor = frappe.qb.DocType("Course Instructor")
	Batch = frappe.qb.DocType("LMS Batch")

	query = (
		frappe.qb.from_(CourseInstructor)
		.join(Batch)
		.on(CourseInstructor.parent == Batch.name)
		.select(Batch.name)
		.where(CourseInstructor.instructor == frappe.session.user)
		.where(Batch.start_date >= getdate())
		.orderby(Batch.start_date, order=frappe.qb.asc)
		.limit(4)
	)

	results = query.run(as_dict=True)
	batches = [row["name"] for row in results]

	for batch in batches:
		batch_details = get_batch_details(batch)
		created_batches.append(batch_details)

	return created_batches


@frappe.whitelist()
def get_admin_live_classes():
	CourseInstructor = frappe.qb.DocType("Course Instructor")
	LMSLiveClass = frappe.qb.DocType("LMS Live Class")

	query = (
		frappe.qb.from_(CourseInstructor)
		.join(LMSLiveClass)
		.on(CourseInstructor.parent == LMSLiveClass.batch_name)
		.select(
			LMSLiveClass.name,
			LMSLiveClass.title,
			LMSLiveClass.description,
			LMSLiveClass.time,
			LMSLiveClass.date,
			LMSLiveClass.duration,
			LMSLiveClass.attendees,
			LMSLiveClass.start_url,
			LMSLiveClass.join_url,
			LMSLiveClass.owner,
		)
		.where(CourseInstructor.instructor == frappe.session.user)
		.where(LMSLiveClass.date >= getdate())
		.orderby(LMSLiveClass.date, order=frappe.qb.asc)
		.limit(4)
	)
	results = query.run(as_dict=True)
	return results


@frappe.whitelist()
def get_admin_evals():
	evals = frappe.get_all(
		"LMS Certificate Request",
		{
			"evaluator": frappe.session.user,
			"date": [">=", getdate()],
			"status": "Upcoming",
		},
		[
			"name",
			"date",
			"start_time",
			"course",
			"evaluator",
			"google_meet_link",
			"member",
			"member_name",
		],
		limit=4,
		order_by="date asc",
	)

	for evaluation in evals:
		evaluation.course_title = frappe.db.get_value("LMS Course", evaluation.course, "title")

	return evals


@frappe.whitelist()
def get_my_courses():
	my_courses = []
	courses = get_my_latest_courses()

	if not len(courses):
		courses = get_featured_home_courses()

	if not len(courses):
		courses = get_popular_courses()

	for course in courses:
		my_courses.append(get_course_details(course))

	return my_courses


def get_my_latest_courses():
	return frappe.get_all(
		"LMS Enrollment",
		{
			"member": frappe.session.user,
		},
		order_by="modified desc",
		limit=3,
		pluck="course",
	)


def get_featured_home_courses():
	return frappe.get_all(
		"LMS Course",
		{"published": 1, "featured": 1},
		order_by="published_on desc",
		limit=3,
		pluck="name",
	)


def get_popular_courses():
	return frappe.get_all(
		"LMS Course",
		{
			"published": 1,
		},
		order_by="enrollments desc",
		limit=3,
		pluck="name",
	)


@frappe.whitelist()
def get_my_batches():
	my_batches = []
	batches = get_my_latest_batches()

	if not len(batches):
		batches = get_upcoming_batches()

	for batch in batches:
		batch_details = get_batch_details(batch)
		if batch_details:
			my_batches.append(batch_details)

	return my_batches


def get_my_latest_batches():
	return frappe.get_all(
		"LMS Batch Enrollment",
		{
			"member": frappe.session.user,
		},
		order_by="creation desc",
		limit=4,
		pluck="batch",
	)


def get_upcoming_batches():
	return frappe.get_all(
		"LMS Batch",
		{
			"published": 1,
			"start_date": [">=", getdate()],
		},
		order_by="start_date asc",
		limit=4,
		pluck="name",
	)


@frappe.whitelist()
def delete_programming_exercise(exercise: str):
	frappe.only_for(["Moderator", "Course Creator", "Batch Evaluator"])
	frappe.db.delete("LMS Programming Exercise Submission", {"exercise": exercise})
	frappe.db.delete("LMS Programming Exercise", exercise)


@frappe.whitelist()
def get_lesson_completion_stats(course: str):
	roles = frappe.get_roles()
	if "Course Creator" not in roles and "Moderator" not in roles:
		frappe.throw(_("You do not have permission to access lesson completion stats."))

	CourseProgress = frappe.qb.DocType("LMS Course Progress")
	LessonReference = frappe.qb.DocType("Lesson Reference")
	ChapterReference = frappe.qb.DocType("Chapter Reference")
	Lesson = frappe.qb.DocType("Course Lesson")

	rows = (
		frappe.qb.from_(LessonReference)
		.join(ChapterReference)
		.on(LessonReference.parent == ChapterReference.chapter)
		.join(Lesson)
		.on(LessonReference.lesson == Lesson.name)
		.left_join(CourseProgress)
		.on(
			(CourseProgress.lesson == LessonReference.lesson)
			& (CourseProgress.course == course)
			& (CourseProgress.status == "Complete")
		)
		.select(
			LessonReference.idx,
			ChapterReference.idx.as_("chapter_idx"),
			CourseProgress.lesson,
			Lesson.title,
			Lesson.name.as_("lesson_name"),
			fn.Count(CourseProgress.name).as_("completion_count"),
		)
		.where(ChapterReference.parent == course)
		.groupby(LessonReference.lesson)
		.orderby(ChapterReference.idx, LessonReference.idx)
		.run(as_dict=True)
	)

	return rows


@frappe.whitelist()
def get_course_assessment_progress(course: str, member: str):
	if not can_modify_course(course):
		frappe.throw(
			_("You do not have permission to access this course's assessment data."), frappe.PermissionError
		)

	quizzes = get_course_quiz_progress(course, member)
	assignments = get_course_assignment_progress(course, member)
	programming_exercises = get_course_programming_exercise_progress(course, member)

	return {
		"quizzes": quizzes,
		"assignments": assignments,
		"exercises": programming_exercises,
	}


def get_course_quiz_progress(course: str, member: str):
	quizzes = get_assessment_from_lesson(course, "quiz")
	attempts = []

	for quiz in quizzes:
		submissions = frappe.get_all(
			"LMS Quiz Submission",
			{
				"quiz": quiz,
				"member": member,
			},
			["name", "score", "percentage", "quiz", "quiz_title"],
			order_by="creation desc",
			limit=1,
		)
		if len(submissions):
			attempts.append(submissions[0])
		else:
			attempts.append(
				{
					"quiz": quiz,
					"quiz_title": frappe.db.get_value("LMS Quiz", quiz, "title"),
					"score": 0,
					"percentage": 0,
				}
			)

	return attempts


def get_course_assignment_progress(course: str, member: str):
	assignments = get_assessment_from_lesson(course, "assignment")
	submissions = []

	for assignment in assignments:
		assignment_subs = frappe.get_all(
			"LMS Assignment Submission",
			{
				"assignment": assignment,
				"member": member,
			},
			["name", "status", "assignment", "assignment_title"],
			order_by="creation desc",
			limit=1,
		)
		if len(assignment_subs):
			submissions.append(assignment_subs[0])
		else:
			submissions.append(
				{
					"assignment": assignment,
					"assignment_title": frappe.db.get_value("LMS Assignment", assignment, "title"),
					"status": "Not Submitted",
				}
			)

	return submissions


def get_course_programming_exercise_progress(course: str, member: str):
	exercises = get_assessment_from_lesson(course, "program")
	submissions = []

	for exercise in exercises:
		exercise_subs = frappe.get_all(
			"LMS Programming Exercise Submission",
			{
				"exercise": exercise,
				"member": member,
			},
			["name", "status", "exercise", "exercise_title"],
			order_by="creation desc",
			limit=1,
		)
		if len(exercise_subs):
			submissions.append(exercise_subs[0])
		else:
			submissions.append(
				{
					"exercise": exercise,
					"exercise_title": frappe.db.get_value("LMS Programming Exercise", exercise, "title"),
					"status": "Not Attempted",
				}
			)

	return submissions


def get_assessment_from_lesson(course: str, assessment_type: str):
	assessments = []
	lessons = frappe.get_all("Course Lesson", {"course": course}, ["name", "title", "content"])

	for lesson in lessons:
		if lesson.content:
			for block in get_editorjs_blocks(lesson.content):
				if block.get("type") == assessment_type:
					data_field = "exercise" if assessment_type == "program" else assessment_type
					assessment_name = (block.get("data") or {}).get(data_field)
					assessments.append(assessment_name)

	return assessments


@frappe.whitelist()
def get_badges(member: str):
	if not has_lms_role():
		frappe.throw(_("You do not have permission to access badges."), frappe.PermissionError)

	badges = frappe.get_all(
		"LMS Badge Assignment",
		{"member": member},
		["name", "member", "badge", "badge_image", "badge_description", "issued_on"],
	)

	return badges


@frappe.whitelist()
def clear_demo_data():
	frappe.only_for("Moderator")
	quiz_title = "Do you know Proteccio Data?"
	if frappe.db.exists("LMS Quiz", {"title": quiz_title}):
		frappe.db.delete("LMS Quiz", {"title": quiz_title})

	demo_course = frappe.get_all("LMS Course", {"title": "A guide to Proteccio Data"}, pluck="name")

	if len(demo_course):
		delete_course(demo_course[0])

	users = ["ash@ipp.com", "john.doe@example.com", "jane.smith@example.com", "jannat@example.com"]
	for user in users:
		if frappe.db.exists("User", user):
			frappe.delete_doc("User", user, ignore_permissions=True)

	frappe.db.set_single_value("LMS Settings", "demo_data_present", False)


@frappe.whitelist()
def import_quiz_questions(quiz: str, questions: str | list):
	"""Bulk-import multiple-choice questions into a quiz from a parsed .txt file.

	`questions` is a list of docs with only: question (raw text), type, marks
	and option_n / is_correct_n fields. Everything else is rejected.
	"""
	if not isinstance(questions, list):
		questions = json.loads(questions)

	frappe.only_for(["Moderator", "Course Creator", "Batch Evaluator", "System Manager"])

	if not frappe.db.exists("LMS Quiz", quiz):
		frappe.throw(_("The quiz does not exist."))

	if not frappe.has_permission("LMS Quiz", ptype="write", doc=quiz):
		frappe.throw(_("You do not have permission to edit this quiz."), frappe.PermissionError)

	quiz_doc = frappe.get_doc("LMS Quiz", quiz)
	created = 0
	errors = []

	for index, item in enumerate(questions, start=1):
		try:
			question_name, marks = _create_imported_question(item)
			quiz_doc.append("questions", {"question": question_name, "marks": marks})
			created += 1
		except Exception as e:
			errors.append({"index": index, "message": str(e)})

	notice = None
	if created:
		if (
			quiz_doc.shuffle_questions
			and quiz_doc.limit_questions_to
			and cint(quiz_doc.limit_questions_to) >= len(quiz_doc.questions)
		):
			quiz_doc.limit_questions_to = 0
			notice = _(
				"Questions imported. The shuffle limit was cleared because it must be "
				"lower than the number of questions in the quiz. Leave it off to use "
				"every question, or set it again with a value smaller than the count."
			)
		quiz_doc.save()

	response = {"created": created, "errors": errors}
	if notice:
		response["message"] = notice
	return response


def _create_imported_question(item):
	item = item or {}
	question_text = str(item.get("question") or "").strip()
	if not question_text:
		frappe.throw(_("Question text is empty."))

	marks = cint(item.get("marks") or 1)
	if marks < 1:
		marks = 1

	type = item.get("type")
	if type != "Choices":
		type = "Choices"

	options = []
	for counter in range(1, 11):
		option = str(item.get(f"option_{counter}") or "").strip()
		if not option:
			continue
		correct = _as_bool(item.get(f"is_correct_{counter}"))
		options.append(
			{"counter": counter, "text": escape_html(option), "correct": correct}
		)

	if len(options) < 2:
		frappe.throw(_("At least two options are required."))
	if not any(option["correct"] for option in options):
		frappe.throw(_("Mark at least one option as the correct answer."))

	question_doc = frappe.new_doc("LMS Question")
	question_text = escape_html(question_text)
	question_text = question_text.replace("\r", "").replace("\n", "<br>")
	question_doc.question = sanitize_html(question_text)
	question_doc.type = type
	for option in options:
		question_doc.set(f"option_{option['counter']}", option["text"])
		question_doc.set(f"is_correct_{option['counter']}", option["correct"])

	question_doc.insert()
	return question_doc.name, marks


def _as_bool(value):
	if isinstance(value, bool):
		return value
	return str(value).strip().lower() in {"1", "true", "yes", "on"}


@frappe.whitelist()
def search_users_by_role(
	txt: str = "",
	roles: str | list | None = None,
	page_length: int = 10,
	names: str | list | None = None,
):
	"""Returns users with `roles` in search_link format. `names` skips the txt match and returns those users directly."""
	frappe.only_for(["Moderator", "Course Creator", "Batch Evaluator"])
	if not roles:
		return []

	if isinstance(roles, str):
		roles = json.loads(roles)

	if isinstance(names, str):
		names = json.loads(names)

	invalid_roles = set(roles) - set(LMS_ROLES)
	if invalid_roles:
		frappe.throw(_("Cannot search for roles: {0}").format(", ".join(invalid_roles)))

	users_with_roles = frappe.get_all(
		"Has Role",
		filters={"role": ["in", roles], "parenttype": "User"},
		pluck="parent",
		distinct=True,
	)

	if not users_with_roles:
		return []

	filters = [
		["name", "in", users_with_roles],
		["name", "not in", ["Administrator", "Guest"]],
		["enabled", "=", 1],
	]
	or_filters = None
	limit = cint(page_length)
	if names:
		filters.append(["name", "in", names])
		limit = len(names)
	else:
		or_filters = [
			["full_name", "like", f"%{txt}%"],
			["name", "like", f"%{txt}%"],
		]

	results = frappe.get_all(
		"User",
		filters=filters,
		or_filters=or_filters,
		fields=["name", "full_name", "user_image"],
		limit_page_length=limit,
		order_by="full_name asc",
	)

	return [
		{
			"value": r.name,
			"description": r.full_name or r.name,
			"label": r.full_name or r.name,
			"user_image": r.user_image,
		}
		for r in results
	]


@frappe.whitelist()
def export_course_as_zip(course_name: str):
	if not can_modify_course(course_name):
		frappe.throw(_("You do not have permission to export this course."), frappe.PermissionError)

	export_course_zip(course_name)


@frappe.whitelist()
def import_course_from_zip(zip_file_path: str):
	frappe.only_for(["Moderator", "Course Creator"])
	return import_course_zip(zip_file_path)


@frappe.whitelist()
def get_schedule_calendar_events():
	"""Events for the Schedule calendar: batches, their timetable sessions
	(lessons/chapters/courses/assessments on dated rows) and upcoming courses.

	Administrative users see everything; students only see what belongs to
	batches they are enrolled in, plus courses they are enrolled in that are
	marked upcoming with a published date.
	"""
	import frappe.utils

	user = frappe.session.user
	is_admin = any(
		role in frappe.get_roles(user)
		for role in ["Moderator", "Course Creator", "Batch Evaluator", "System Manager"]
	)

	batch_filters = {"published": 1}
	if not is_admin:
		enrolled = frappe.get_all(
			"LMS Batch Enrollment",
			filters={"member": user},
			pluck="batch",
		)
		batch_filters["name"] = ["in", enrolled or [""]]
	else:
		batch_filters["name"] = ["is", "set"]

	batches = frappe.get_all(
		"LMS Batch",
		filters=batch_filters,
		fields=["name", "title", "start_date", "end_date", "start_time", "end_time"],
		order_by="start_date",
	)
	batches = [
		b
		for b in batches
		if b.start_date
	]

	timetable = []
	titles = {}
	batch_names = [b.name for b in batches]
	if batch_names:
		rows = frappe.get_all(
			"LMS Batch Timetable",
			filters={"parent": ["in", batch_names], "date": ["is", "set"]},
			fields=[
				"name",
				"parent",
				"reference_doctype",
				"reference_docname",
				"date",
				"start_time",
				"end_time",
				"duration",
				"milestone",
			],
			order_by="date",
		)
		refs = {}
		for row in rows:
			if row.reference_doctype and row.reference_docname:
				refs.setdefault(row.reference_doctype, set()).add(row.reference_docname)

		for doctype, names in refs.items():
			docs = frappe.get_all(
				doctype,
				filters={"name": ["in", list(names)]},
				fields=["name", "title"],
			)
			for doc in docs:
				titles[(doctype, doc.name)] = doc.title or doc.name

		label_of = {
			"Course Lesson": _("Lesson"),
			"Course Chapter": _("Chapter"),
			"LMS Course": _("Course"),
			"LMS Assessment": _("Assessment"),
			"LMS Quiz": _("Quiz"),
			"LMS Assignment": _("Assignment"),
		}
		for row in rows:
			timetable.append(
				{
					"name": row.name,
					"batch": row.parent,
					"kind": (label_of.get(row.reference_doctype, _("Session"))),
					"title": titles.get(
						(row.reference_doctype, row.reference_docname),
						row.reference_docname,
					),
					"reference_doctype": row.reference_doctype,
					"reference_docname": row.reference_docname,
					"date": row.date,
					"start_time": row.start_time,
					"end_time": row.end_time,
					"duration": row.duration,
					"milestone": row.milestone,
				}
			)

	upcoming_filters = {"upcoming": 1, "published_on": ["is", "set"]}
	if not is_admin:
		enrolled_courses = frappe.get_all(
			"LMS Enrollment",
			filters={"member": user},
			pluck="course",
		)
		upcoming_filters["name"] = ["in", enrolled_courses or [""]]
	if is_admin or upcoming_filters.get("name"):
		upcoming_courses = frappe.get_all(
			"LMS Course",
			filters=upcoming_filters,
			fields=["name", "title", "published_on"],
			order_by="published_on",
		)
	else:
		upcoming_courses = []

	return {
		"batches": batches,
		"timetable": timetable,
		"upcoming_courses": upcoming_courses,
	}


def _can_view_course_updates(course: str) -> bool:
	"""Course updates are visible to the course team and to members of the
	course; published courses are visible to everyone logged in."""
	if frappe.session.user == "Guest":
		return False
	if can_modify_course(course):
		return True
	published = frappe.db.get_value("LMS Course", course, "published")
	if published:
		return True
	return bool(
		frappe.db.exists(
			"LMS Enrollment", {"course": course, "member": frappe.session.user}
		)
	)


@frappe.whitelist()
def get_course_updates(course: str):
	"""Latest updates/announcements for a course. Pinned updates come first,
	then newest first."""
	if not _can_view_course_updates(course):
		frappe.throw(
			_("You do not have permission to view updates for this course."),
			frappe.PermissionError,
		)

	updates = frappe.get_all(
		"LMS Course Update",
		filters={"course": course},
		fields=[
			"name",
			"title",
			"message",
			"pinned",
			"published_on",
			"creation",
			"owner",
		],
		order_by="pinned desc, published_on desc, creation desc",
	)

	for update in updates:
		update.sender_full_name = frappe.db.get_value(
			"User", update.owner, "full_name"
		) or update.owner
		update.sender_image = frappe.db.get_value("User", update.owner, "user_image")

	return updates


@frappe.whitelist()
def save_course_update(course: str, title: str, message: str, pinned: int = 0, name: str | None = None):
	"""Create or update a course-level update. Only the course team and
	moderators can manage updates."""
	if not can_modify_course(course):
		frappe.throw(
			_("You do not have permission to manage updates for this course."),
			frappe.PermissionError,
		)

	if not title or not str(title).strip():
		frappe.throw(_("Title is required for a course update."))
	message = sanitize_html(message or "")
	if not message.strip():
		frappe.throw(_("Message is required for a course update."))

	if name:
		doc = frappe.get_doc("LMS Course Update", name)
		if doc.course != course:
			frappe.throw(
				_("This update does not belong to the given course."),
				frappe.PermissionError,
			)
	else:
		doc = frappe.new_doc("LMS Course Update")
		doc.course = course

	doc.title = title
	doc.message = message
	doc.pinned = 1 if pinned else 0
	doc.save(ignore_permissions=True)

	return doc.name


@frappe.whitelist()
def delete_course_update(name: str):
	"""Delete a course update. Restricted to the course team and moderators."""
	doc = frappe.get_doc("LMS Course Update", name)
	if not can_modify_course(doc.course):
		frappe.throw(
			_("You do not have permission to delete updates for this course."),
			frappe.PermissionError,
		)

	frappe.delete_doc("LMS Course Update", name, ignore_permissions=True)
	return name


# ---------------------------------------------------------------------------
# Certificates: student centre, public verification, administration
#
# Every endpoint below addresses a certificate by its public `certificate_id`
# (CERT-2026-000001). The internal document name is never accepted from or
# returned to the client, so database identifiers cannot leak through URLs,
# API responses or the browser.
# ---------------------------------------------------------------------------

# Real columns only: this list is also used as the SQL `fields` argument of the
# list endpoints. Computed values (`verification_url`, `has_pdf`) are added by
# serialize_certificate instead, because Frappe cannot select a column that does
# not exist.
CERTIFICATE_PUBLIC_FIELDS = [
	"certificate_id",
	"certificate_type",
	"status",
	"course_title",
	"chapter_title",
	"lesson_title",
	"batch_title",
	"issue_date",
	"expiry_date",
	"published",
	"pdf",
]


def get_certificate_by_public_id(certificate_id: str):
	"""Resolve a public certificate ID to a document, or throw."""
	from lms.lms.doctype.lms_certificate.lms_certificate import (
		get_certificate_by_public_id as resolve,
	)

	name = resolve(certificate_id)
	if not name:
		frappe.throw(_("Certificate not found."), frappe.DoesNotExistError)
	return frappe.get_doc("LMS Certificate", name)


def is_certificate_admin() -> bool:
	from lms.lms.doctype.lms_certificate.lms_certificate import PRIVILEGED_ROLES

	return bool(PRIVILEGED_ROLES & set(frappe.get_roles()))


def can_view_certificate(certificate) -> bool:
	"""Students see their own; privileged roles see everything."""
	if is_certificate_admin():
		return True
	return certificate.member == frappe.session.user


def decorate_certificate_rows(rows):
	"""Add the computed verification link to already-fetched certificate rows.

	`verification_url` is derived from the public ID and the site host, so it
	cannot be selected as a column; it is attached here for the list endpoints
	exactly as serialize_certificate does for single certificates.
	"""
	from lms.lms.certificate_automation import get_verification_url

	for row in rows:
		row["verification_url"] = get_verification_url(row.get("certificate_id"))
		row["has_pdf"] = bool(row.get("pdf"))
	return rows


def serialize_certificate(certificate) -> dict:
	from lms.lms.certificate_automation import get_verification_url

	data = certificate.as_dict(no_nulls=False)
	payload = {field: data.get(field) for field in CERTIFICATE_PUBLIC_FIELDS}
	payload["verification_url"] = get_verification_url(certificate.certificate_id)
	payload["has_pdf"] = bool(certificate.pdf)
	return payload


@frappe.whitelist()
def get_my_certificates():
	"""The signed-in student's own certificates, newest first.

	Filtered by member in the query (not by a client-supplied filter) so one
	student can never read another's certificates through this endpoint.
	"""
	return decorate_certificate_rows(
		frappe.get_all(
			"LMS Certificate",
			filters={"member": frappe.session.user},
			fields=CERTIFICATE_PUBLIC_FIELDS,
			order_by="issue_date desc, creation desc",
			limit=500,
		)
	)


@frappe.whitelist()
def get_certificate(certificate_id: str):
	certificate = get_certificate_by_public_id(certificate_id)
	if not can_view_certificate(certificate):
		frappe.throw(_("You do not have permission to view this certificate."), frappe.PermissionError)
	return serialize_certificate(certificate)


@frappe.whitelist(allow_guest=True)
def verify_certificate(certificate_id: str):
	"""Public verification.

	Deliberately returns a minimal, non-identifying payload: enough to confirm the
	certificate exists and whether it is still valid, and nothing that would leak
	private data (no email, no user id, no internal name, no scores, no evaluator).
	"""
	from lms.lms.certificate_automation import get_organization_name

	name = frappe.db.get_value(
		"LMS Certificate", {"certificate_id": certificate_id}, "name"
	)
	if not name:
		return {"found": False}

	row = frappe.db.get_value(
		"LMS Certificate",
		name,
		[
			"certificate_id",
			"status",
			"certificate_type",
			"course_title",
			"chapter_title",
			"lesson_title",
			"issue_date",
			"expiry_date",
		],
		as_dict=True,
	)
	return {
		"found": True,
		"certificate_id": row.certificate_id,
		"status": row.status,
		"certificate_type": row.certificate_type,
		"course_title": row.course_title,
		"chapter_title": row.chapter_title,
		"lesson_title": row.lesson_title,
		"issue_date": row.issue_date,
		"expiry_date": row.expiry_date,
		"organization": get_organization_name(),
	}


@frappe.whitelist()
def get_certificate_pdf_url(certificate_id: str):
	"""A time-limited download URL for the stored PDF.

	The PDF is stored as a private Frappe File, so this returns a
	`/private/files/...` URL that only resolves for a session that is allowed to
	see the certificate. Regenerates on demand when the file is missing, which
	self-heals a certificate whose earlier PDF job failed.
	"""
	certificate = get_certificate_by_public_id(certificate_id)
	if not can_view_certificate(certificate):
		frappe.throw(_("You do not have permission to view this certificate."), frappe.PermissionError)
	if certificate.status == "Revoked":
		frappe.throw(
			_("This certificate has been revoked and can no longer be downloaded."),
			frappe.PermissionError,
		)
	if not certificate.pdf:
		from lms.lms.certificate_automation import generate_certificate_pdf

		generate_certificate_pdf(certificate.name)
		certificate.reload()
	return {"url": certificate.pdf, "file_name": f"{certificate.certificate_id}.pdf"}


@frappe.whitelist()
def revoke_certificate(certificate_id: str, reason: str = None):
	"""Revoke a certificate. History is kept; nothing is deleted."""
	if not is_certificate_admin():
		frappe.throw(_("Only an administrator can revoke a certificate."), frappe.PermissionError)
	certificate = get_certificate_by_public_id(certificate_id)
	if certificate.status == "Revoked":
		return serialize_certificate(certificate)
	certificate.flags.allow_revoke = True
	certificate.status = "Revoked"
	certificate.revocation_reason = reason
	certificate.save(ignore_permissions=True)
	return serialize_certificate(certificate)


@frappe.whitelist()
def reinstate_certificate(certificate_id: str):
	if not is_certificate_admin():
		frappe.throw(
			_("Only an administrator can reinstate a certificate."), frappe.PermissionError
		)
	certificate = get_certificate_by_public_id(certificate_id)
	if certificate.status != "Revoked":
		return serialize_certificate(certificate)
	certificate.flags.allow_revoke = True
	certificate.status = "Valid"
	certificate.revoked_on = None
	certificate.revoked_by = None
	certificate.revocation_reason = None
	certificate.save(ignore_permissions=True)
	return serialize_certificate(certificate)


@frappe.whitelist()
def regenerate_certificate_pdf(certificate_id: str):
	"""Rebuild the PDF in place.

	The public certificate ID and the issuance record are preserved, so links
	already distributed to the learner keep resolving to the same certificate.
	"""
	certificate = get_certificate_by_public_id(certificate_id)
	if not can_view_certificate(certificate):
		frappe.throw(
			_("You do not have permission to regenerate this certificate."), frappe.PermissionError
		)
	if certificate.status == "Revoked":
		frappe.throw(
			_("A revoked certificate cannot be regenerated."), frappe.PermissionError
		)
	from lms.lms.certificate_automation import generate_certificate_pdf

	generate_certificate_pdf(certificate.name)
	return serialize_certificate(certificate.reload())


@frappe.whitelist()
def get_all_certificates(
	status: str = None,
	certificate_type: str = None,
	course: str = None,
	member: str = None,
):
	"""Admin listing for the certificate management screen.

	Filters are flat scalar arguments rather than a client-supplied dict so the
	only things a caller can influence are the four allow-listed fields, and
	each is matched against a real column.
	"""
	if not is_certificate_admin():
		frappe.throw(_("You do not have permission to view all certificates."), frappe.PermissionError)
	conditions = {}
	for field, value in (
		("status", status),
		("certificate_type", certificate_type),
		("course", course),
		("member", member),
	):
		if value:
			conditions[field] = value
	rows = frappe.get_all(
		"LMS Certificate",
		filters=conditions,
		# `fields` never includes `name`, so the internal document name cannot
		# reach the client.
		fields=["member_name"] + CERTIFICATE_PUBLIC_FIELDS,
		order_by="creation desc",
		limit_page_length=100,
	)
	return decorate_certificate_rows(rows)


@frappe.whitelist()
def backfill_course_certificates(course: str, member: str = None):
	"""Issue any certificate a member has earned but is missing.

	Recovery path for a failed background job: it is idempotent, so running it
	for a fully-issued course changes nothing.
	"""
	if not is_certificate_admin() and not can_modify_course(course):
		frappe.throw(
			_("You do not have permission to manage certificates for this course."),
			frappe.PermissionError,
		)
	from lms.lms.certificate_automation import issue_all_due_certificates

	issued = issue_all_due_certificates(course, member)
	return {"issued": len(issued)}


# A deliberately non-existent member, so a preview can never surface a real
# student's name or progress. The name shown is the synthetic one below.
PREVIEW_MEMBER = "certificate-preview@example.invalid"
PREVIEW_MEMBER_NAME = "Jane Doe"
PREVIEW_CERTIFICATE_ID = "CERT-0000-PREVIEW"


@frappe.whitelist()
def preview_certificate_template(course: str, certificate_type: str = "Course", template: str = None):
	"""Render what a certificate for this course would look like. Creates nothing.

	The course form needs to show the effect of a template choice before anyone
	completes anything, so this renders the real Print Format against the real
	course data - title, chapters, lessons, evaluator, branding - using a
	synthetic learner. No `LMS Certificate` row, file or public ID is created;
	the document is built in memory and thrown away.
	"""
	from lms.lms.certificate_automation import (
		LEVEL_TOGGLES,
		build_certificate_context,
		get_effective_certificate_settings,
		get_template_for_type,
		render_certificate_html,
	)

	if not is_certificate_admin() and not can_modify_course(course):
		frappe.throw(
			_("You do not have permission to manage certificates for this course."),
			frappe.PermissionError,
		)

	if certificate_type not in LEVEL_TOGGLES:
		frappe.throw(_("Unknown certificate type."))

	if not frappe.db.exists("LMS Course", course):
		frappe.throw(_("Course not found."), frappe.DoesNotExistError)

	settings = get_effective_certificate_settings(course)
	resolved = template or get_template_for_type(settings, certificate_type)

	# A client-supplied template is only honoured when it really is a certificate
	# print format. Without this check the endpoint would render any Print Format
	# in the system, including ones for unrelated doctypes.
	if template and frappe.db.get_value(
		"Print Format", template, ["doc_type", "disabled"]
	) != ["LMS Certificate", 0]:
		frappe.throw(_("Not a certificate template."), frappe.PermissionError)

	doc = frappe.new_doc("LMS Certificate")
	doc.course = course
	doc.certificate_type = certificate_type
	doc.member = PREVIEW_MEMBER
	doc.member_name = PREVIEW_MEMBER_NAME
	doc.certificate_id = PREVIEW_CERTIFICATE_ID
	doc.issue_date = nowdate()
	doc.template = resolved
	_apply_preview_entity(doc, course, certificate_type)

	context = build_certificate_context(doc)
	# A preview has no real completion to read, so the date line would render
	# blank. Fall back to the issue date rather than show an empty field.
	context["COMPLETION_DATE"] = context["COMPLETION_DATE"] or context["ISSUE_DATE"]

	return {
		"html": render_certificate_html(doc, context=context, for_preview=True),
		"template": resolved,
		"certificate_type": certificate_type,
		"course": course,
		"sample_learner": PREVIEW_MEMBER_NAME,
		"chapter_title": context.get("CHAPTER_NAME") or "",
		"lesson_title": context.get("LESSON_NAME") or context.get("UNIT_NAME") or "",
	}


def _apply_preview_entity(doc, course: str, certificate_type: str):
	"""Point the preview at a real chapter/lesson/unit of this course.

	Without this the level-specific placeholders would render empty and a
	chapter, lesson or unit template would be impossible to judge. Everything
	is scoped to the course being edited via `Course Lesson.course` /
	`Course Chapter.course`, so the preview can never show a neighbouring
	course's content.
	"""
	from lms.lms.certificate_automation import get_chapter_lesson_names

	if certificate_type == "Course":
		return

	if certificate_type in ("Lesson", "Unit"):
		filters = {"course": course}
		if certificate_type == "Lesson":
			filters["parent_lesson"] = ("in", ["", None])
		else:
			# A unit is a child lesson, so it is one that has a parent.
			filters["parent_lesson"] = ("!=", "")
		lesson = frappe.db.get_value("Course Lesson", filters, "name")
		if not lesson:
			frappe.throw(
				_("This course has no {0} yet.").format(
					"lessons" if certificate_type == "Lesson" else "units"
				)
			)
		doc.lesson = lesson
		doc.lesson_title = frappe.db.get_value("Course Lesson", lesson, "title")
		doc.chapter = frappe.db.get_value("Course Lesson", lesson, "chapter")
		return

	chapter = frappe.db.get_value("Course Chapter", {"course": course}, "name")
	if not chapter:
		frappe.throw(_("This course has no chapters yet."))
	doc.chapter = chapter
	doc.chapter_title = frappe.db.get_value("Course Chapter", chapter, "title")
	# Show a lesson under the chapter when there is one, so a chapter template
	# that also prints lesson context is not evaluated blank. The helper returns
	# a set, so it is sorted to keep the preview stable between reloads.
	lessons = sorted(get_chapter_lesson_names(chapter))
	if lessons:
		doc.lesson = lessons[0]
		doc.lesson_title = frappe.db.get_value("Course Lesson", doc.lesson, "title")


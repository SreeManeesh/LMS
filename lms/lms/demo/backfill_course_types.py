import frappe


def backfill():
	"""Assign course_type (Free / Paid / Featured) to every course and seed
	one upgraded demo student on a Featured course so the paywall flow can be
	shown, leaving other Featured courses unpaid to demonstrate the upgrade.

	Run with: bench --site lms.localhost execute lms.demo.backfill_course_types.backfill
	"""
	courses = frappe.get_all(
		"LMS Course",
		fields=["name", "title", "paid_course", "enable_certification", "course_price"],
		order_by="enrollments desc",
	)

	featured = [c for c in courses if c.enable_certification][:3]
	featured_names = {c.name for c in featured}

	summary = {"Featured": 0, "Paid": 0, "Free": 0}
	for course in courses:
		if course.name in featured_names:
			course_type = "Featured"
		elif course.paid_course:
			course_type = "Paid"
		else:
			course_type = "Free"

		doc = frappe.get_doc("LMS Course", course.name)
		doc.course_type = course_type
		doc.save(ignore_permissions=True)
		summary[course_type] += 1

	upgrade_member = "demo.alice@example.com"
	upgrade_course = sorted(featured_names)[0] if featured_names else None
	if upgrade_course and frappe.db.exists("User", upgrade_member):
		if not frappe.db.exists(
			"LMS Enrollment", {"member": upgrade_member, "course": upgrade_course}
		):
			enrollment = frappe.new_doc("LMS Enrollment")
			enrollment.update({"course": upgrade_course, "member": upgrade_member})
			enrollment.save(ignore_permissions=True)

		source_name = frappe.db.get_value("LMS Source", {"source": "Demo"}, "name")
		if not source_name:
			source_doc = frappe.new_doc("LMS Source")
			source_doc.update({"source": "Demo"})
			source_doc.save(ignore_permissions=True)
			source_name = source_doc.name

		address_name = frappe.db.get_value("Address", {"email_id": upgrade_member}, "name")
		if not address_name:
			address_doc = frappe.new_doc("Address")
			address_doc.update(
				{
					"address_title": "Demo Student",
					"address_type": "Billing",
					"is_primary_address": 1,
					"email_id": upgrade_member,
					"address_line1": "Demo Address",
					"city": "Bengaluru",
					"country": "India",
				}
			)
			address_doc.save(ignore_permissions=True)
			address_name = address_doc.name

		if not frappe.db.exists(
			"LMS Payment",
			{
				"payment_for_document_type": "LMS Course",
				"payment_for_document": upgrade_course,
				"member": upgrade_member,
				"payment_received": 1,
				"payment_for_certificate": 0,
			},
		):
			payment = frappe.new_doc("LMS Payment")
			payment.update(
				{
					"member": upgrade_member,
					"billing_name": "Demo Student",
					"source": source_name,
					"address": address_name,
					"amount": 0,
					"currency": "INR",
					"payment_received": 1,
					"payment_for_document_type": "LMS Course",
					"payment_for_document": upgrade_course,
					"payment_for_certificate": 0,
				}
			)
			payment.save(ignore_permissions=True)

	frappe.db.commit()
	print(f"Course types set: {summary}")
	if upgrade_course:
		print(f"Upgraded {upgrade_member} on Featured course: {upgrade_course}")


def configure_paid_demo():
	"""Give a handful of Free courses a Paid type and realistic prices, and
	set prices on Featured courses so the upgrade amount is visible.

	Run with: bench --site lms.localhost execute lms.demo.backfill_course_types.configure_paid_demo
	"""
	featured = frappe.get_all("LMS Course", filters={"course_type": "Featured"}, fields=["name", "course_price"])
	free = frappe.get_all(
		"LMS Course",
		filters={"course_type": "Free", "published": 1},
		fields=["name"],
		order_by="enrollments desc",
	)

	prices = {0: 299, 1: 499, 2: 999}
	for index, course in enumerate(free[:3]):
		doc = frappe.get_doc("LMS Course", course.name)
		doc.course_type = "Paid"
		doc.course_price = prices[index]
		doc.currency = doc.currency or "INR"
		doc.save(ignore_permissions=True)

	for course in featured:
		if not course.course_price:
			doc = frappe.get_doc("LMS Course", course.name)
			doc.course_price = 499
			doc.currency = doc.currency or "INR"
			doc.save(ignore_permissions=True)

	frappe.db.commit()
	print("Paid/Featured pricing configured")


def sync_doctype():
	"""Force-sync the LMS Course doctype (adds the course_type column)."""
	frappe.reload_doctype("LMS Course", force=True)
	frappe.db.commit()
	print("LMS Course doctype reloaded")


def deep_sync():
	"""In-process check: does reload_doctype merge the field at all?"""
	from frappe.modules.import_file import import_file_by_path
	from frappe.modules import get_module_path
	from frappe.modules.utils import scrub_dt_dn
	import os

	module = frappe.db.get_value("DocType", "LMS Course", "module")
	dt, dn = scrub_dt_dn("doctype", "LMS Course")
	path = os.path.join(get_module_path(module), os.path.join(dt, dn, f"{dn}.json"))
	print("import path:", path, "| exists:", os.path.exists(path))
	import hashlib

	digest = hashlib.md5(open(path, "rb").read()).hexdigest()
	stored = frappe.db.get_value("DocType", "LMS Course", "migration_hash")
	print("file hash:", digest, "| stored hash:", stored, "| equal:", digest == stored)
	print("modified:", frappe.db.get_value("DocType", "LMS Course", "modified"))
	imported = import_file_by_path(path, force=True)
	print("import_file_by_path force=True returned:", imported)
	print("in-process has_field:", frappe.get_meta("LMS Course").has_field("course_type"))
	frappe.db.commit()
	cols = frappe.db.sql(
		"SELECT COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=%s AND TABLE_NAME='tabLMS Course'",
		frappe.conf.db_name,
	)
	print("has course_type column:", any(c[0] == "course_type" for c in cols))


import importlib


def probe():
	"""Report which physical copies lms.lms.* modules resolve to."""
	mod = importlib.import_module("lms.lms.utils")
	print("lms.lms.utils from:", mod.__file__)
	print("has has_full_course_access:", hasattr(mod, "has_full_course_access"))
	api = importlib.import_module("lms.lms.api")
	print("lms.lms.api from:", api.__file__)
	print("has get_user_info:", hasattr(api, "get_user_info"))
	pkg_mod = importlib.import_module("lms.utils")
	print("lms.utils from:", pkg_mod.__file__)


def seed_paywall_demo():
	"""Enroll bob in the second (unpaid) Featured course to demo the paywall."""
	target = frappe.db.get_all("LMS Course", filters={"course_type": "Featured"}, fields=["name"])
	for candidate in target:
		if candidate.name != "sample-course":  # sample-course is alice's upgraded one
			if not frappe.db.exists(
				"LMS Enrollment", {"member": "demo.bob@example.com", "course": candidate.name}
			):
				enrollment = frappe.new_doc("LMS Enrollment")
				enrollment.update({"course": candidate.name, "member": "demo.bob@example.com"})
				enrollment.save(ignore_permissions=True)
			print("seed paywall demo on:", candidate.name)
	frappe.db.commit()


def verify():
	"""End-to-end sanity checks for the Featured paywall + roles."""
	featured_courses = frappe.db.get_all(
		"LMS Course", filters={"course_type": "Featured"}, fields=["name"]
	)
	print("featured courses:", [c.name for c in featured_courses])

	bob_enrolled = frappe.db.get_all(
		"LMS Enrollment", filters={"member": "demo.bob@example.com"}, fields=["course"]
	)
	bob_featured = next(
		(e.course for e in bob_enrolled if e.course in {c.name for c in featured_courses}),
		None,
	)
	print("bob's featured course:", bob_featured)

	frappe.set_user("demo.bob@example.com")
	if bob_featured:
		details = frappe.call("lms.lms.utils.get_course_details", course=bob_featured)
		print(
			"bob details course_type:", details.get("course_type"),
			"| has_full_access:", details.get("has_full_access"),
		)
		from lms.lms.utils import raise_featured_paywall_if_needed

		try:
			raise_featured_paywall_if_needed(bob_featured)
			print("bob paywall: NO ERROR (unexpected)")
		except frappe.PermissionError:
			print("bob paywall: PermissionError as expected (unpaid)")

	frappe.set_user("demo.alice@example.com")
	details = frappe.call("lms.lms.utils.get_course_details", course="sample-course")
	print("alice details course_type:", details.get("course_type"), "| has_full_access:", details.get("has_full_access"))

	from lms.lms.utils import raise_featured_paywall_if_needed

	try:
		raise_featured_paywall_if_needed("sample-course")
		print("alice paywall: no error as expected (upgraded)")
	except frappe.PermissionError:
		print("alice paywall: PermissionError (unexpected!)")

	frappe.set_user("Administrator")
	print("admin is_admin_user:", frappe.call("lms.lms.api.get_user_info").get("is_admin_user"))
	frappe.set_user("demo.bob@example.com")
	print("bob is_admin_user:", frappe.call("lms.lms.api.get_user_info").get("is_admin_user"))
	frappe.set_user("Administrator")


def publish_featured():
	for name in frappe.db.get_all("LMS Course", filters={"course_type": "Featured"}, pluck="name"):
		frappe.db.set_value("LMS Course", name, "published", 1)
	frappe.db.commit()
	print("published:", frappe.db.get_all("LMS Course", filters={"course_type": "Featured", "published": 1}, pluck="name"))


def attach_demo_quiz():
	"""Attach the free-floating quiz to a lesson of the unpaid Featured course."""
	lesson = frappe.db.get_value("Course Lesson", {"course": "sample-course-2"}, "name")
	if lesson and frappe.db.exists("LMS Quiz", "untitled-quiz"):
		frappe.db.set_value("Course Lesson", lesson, "quiz_id", "untitled-quiz")
		frappe.db.commit()
		print("attached untitled-quiz to", lesson)


def list_featured_lessons():
	rows = frappe.db.get_all(
		"Course Lesson",
		filters={"course": ["in", ["sample-course", "sample-course-2"]]},
		fields=["name", "title", "quiz_id"],
		limit_page_length=30,
	)
	print(rows)
	attached = [r for r in rows if r.get("quiz_id")]
	print("lessons with quiz:", attached)


def list_quizzes():
	qs = frappe.get_all("LMS Quiz", fields=["name", "title", "course"], limit_page_length=50)
	print(qs)


def check_schema():
	"""Diagnostic: which DB bench uses and whether course_type exists."""
	import json
	import os

	print("db_name:", frappe.conf.db_name)
	cols = frappe.db.sql(
		"SELECT COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=%s AND TABLE_NAME='tabLMS Course' AND COLUMN_NAME='course_type'",
		frappe.conf.db_name,
	)
	print("course_type column:", cols)
	print(
		"courses:",
		len(frappe.db.get_all("LMS Course", limit_page_length=0)),
	)
	print(
		"course_type in meta:",
		frappe.db.get_value("DocField", {"parent": "LMS Course", "fieldname": "course_type"}, "fieldname"),
	)
	print(
		"get_meta has_field:",
		frappe.get_meta("LMS Course").has_field("course_type"),
	)
	pymodule = frappe.get_pymodule_path("lms")
	json_path = os.path.join(pymodule, "doctype", "lms_course", "lms_course.json")
	print("json path:", json_path, "exists:", os.path.exists(json_path))
	try:
		parsed = json.load(open(json_path))
		print("json fields:", [f.get("fieldname") for f in parsed.get("fields", []) if f.get("fieldname") == "course_type"])
	except Exception as e:
		print("json error:", e)
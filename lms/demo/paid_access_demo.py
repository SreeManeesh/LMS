"""Demo helpers for paid-course gating, admin unlock and 6-month validity.

Run with:
    bench --site lms.localhost execute lms.demo.paid_access_demo.state
    bench --site lms.localhost execute lms.demo.paid_access_demo.seed_paid_flags
    bench --site lms.localhost execute lms.demo.paid_access_demo.give_payment
    bench --site lms.localhost execute lms.demo.paid_access_demo.expire
    bench --site lms.localhost execute lms.demo.paid_access_demo.admin_unlock
    bench --site lms.localhost execute lms.demo.paid_access_demo.admin_revoke
    bench --site lms.localhost execute lms.demo.paid_access_demo.self_enroll_attempt
    bench --site lms.localhost execute lms.demo.paid_access_demo.purge
"""

import frappe
from frappe.utils import add_months, getdate

PAID_COURSE = "proteccio-certified-website-compliance-specialist-pd-mc01"
STUDENT = "demo.bob@example.com"


def _payment(backdate_months: int = 0):
	frappe.set_user("Administrator")
	address = frappe.new_doc("Address")
	address.update(
		{
			"address_title": "Paid Access Demo",
			"address_line1": "1 Demo Street",
			"city": "Bengaluru",
			"country": "India",
		}
	)
	address.insert(ignore_permissions=True)
	payment = frappe.new_doc("LMS Payment")
	payment.update(
		{
			"member": STUDENT,
			"payment_for_document_type": "LMS Course",
			"payment_for_document": PAID_COURSE,
			"payment_received": 1,
			"payment_for_certificate": 0,
			"amount": 499,
			"billing_name": "Bob Demo",
			"address": address.name,
			"source": "Demo",
			"transaction_id": f"paid-access-demo-{frappe.utils.now_datetime().timestamp()}",
		}
	)
	payment.insert(ignore_permissions=True)
	if backdate_months:
		new_creation = add_months(getdate(), -backdate_months)
		frappe.db.sql(
			"UPDATE `tabLMS Payment` SET creation = %s, modified = %s WHERE name = %s",
			(new_creation, new_creation, payment.name),
		)
	frappe.db.commit()
	return payment.name


def _enrollment(force: bool = False):
	if not force and frappe.db.exists("LMS Enrollment", {"course": PAID_COURSE, "member": STUDENT}):
		return
	frappe.set_user("Administrator")
	enrollment = frappe.new_doc("LMS Enrollment")
	enrollment.update({"member": STUDENT, "course": PAID_COURSE})
	enrollment.insert(ignore_permissions=True)
	frappe.db.commit()


def seed_paid_flags():
	"""Make sure every course_type == Paid course also carries legacy paid_course=1."""
	changed = 0
	for name in frappe.get_all("LMS Course", filters={"course_type": "Paid"}, pluck="name"):
		if not frappe.db.get_value("LMS Course", name, "paid_course"):
			frappe.db.set_value("LMS Course", name, "paid_course", 1)
			changed += 1
	frappe.db.commit()
	print(f"paid_course=1 set on {changed} course(s)")


def give_payment():
	_enrollment(force=False)
	payment = _payment(backdate_months=0)
	print(f"payment {payment} recorded for {STUDENT} on {PAID_COURSE}")
	verify()


def expire():
	payment = frappe.db.get_value(
		"LMS Payment",
		{
			"payment_for_document_type": "LMS Course",
			"payment_for_document": PAID_COURSE,
			"member": STUDENT,
			"payment_received": 1,
			"payment_for_certificate": 0,
		},
		"name",
		order_by="creation desc",
	)
	if not payment:
		print("no payment row to expire; run give_payment first")
		return
	backdate = add_months(getdate(), -8)
	frappe.db.sql(
		"UPDATE `tabLMS Payment` SET creation = %s, modified = %s WHERE name = %s",
		(backdate, backdate, payment),
	)
	frappe.db.commit()
	print(f"payment {payment} backdated to {backdate} (>6 months ago)")
	verify()


def admin_unlock():
	_enrollment(force=False)
	name = frappe.db.get_value("LMS Enrollment", {"course": PAID_COURSE, "member": STUDENT}, "name")
	frappe.db.set_value("LMS Enrollment", name, "admin_unlocked", 1)
	frappe.db.commit()
	print(f"admin_unlocked=1 on enrollment {name}")
	verify()


def admin_revoke():
	name = frappe.db.get_value("LMS Enrollment", {"course": PAID_COURSE, "member": STUDENT}, "name")
	if name:
		frappe.db.set_value("LMS Enrollment", name, "admin_unlocked", 0)
		frappe.db.commit()
	print("admin_unlocked reset to 0")
	verify()


def self_enroll_attempt():
	"""Student tries to create an enrollment on a paid course they are not
	enrolled in yet — must be rejected until a payment exists."""
	from lms.lms.utils import get_course_access

	target = "a-guide-to-frappe-learning"  # Paid, bob not enrolled
	before = get_course_access(target, STUDENT)
	print("student access before:", before)
	frappe.set_user(STUDENT)
	try:
		enrollment = frappe.new_doc("LMS Enrollment")
		enrollment.update({"member": STUDENT, "course": target})
		enrollment.insert()
		print("SELF-ENROLLMENT ALLOWED (BUG):", enrollment.name)
	except Exception as exc:
		print("self-enrollment rejected:", exc)
	frappe.set_user("Administrator")


def lesson_gate():
	"""Lesson access for the three key student/payment permutations."""
	from lms.lms.permissions import can_access_lesson

	def lesson_of(course):
		chap = frappe.get_all("Chapter Reference", {"parent": course}, pluck="chapter", limit=1)
		if not chap:
			return None
		return frappe.db.get_value("Lesson Reference", {"parent": chap[0]}, "lesson")

	def check(user, course, note):
		frappe.set_user(user)
		lesson = lesson_of(course)
		got = can_access_lesson(lesson) if lesson else "no lesson"
		print(note, "=>", got)
		frappe.set_user("Administrator")

	check("demo.bob@example.com", "sample-course-2", "bob: Featured UNPAID -> expect False")
	check("demo.alice@example.com", "sample-course", "alice: Featured PAID -> expect True")
	check(STUDENT, PAID_COURSE, f"{STUDENT}: Paid EXPIRED -> expect False")


def billing_flow():
	"""verify_billing_access allows renewal/upgrade only while access is missing."""
	from lms.lms.api import verify_billing_access

	frappe.set_user(STUDENT)
	access, message = verify_billing_access("LMS Course", PAID_COURSE, "course")
	print(f"{STUDENT} on expired paid course, allow_rebuy =", access, "|", message)
	access, message = verify_billing_access("LMS Course", "sample-course-2", "course")
	print("bob on unpaid featured course, allow_upgrade =", access, "|", message)
	frappe.set_user("demo.alice@example.com")
	access, message = verify_billing_access("LMS Course", "sample-course", "course")
	print("alice on paid-up featured course, allow =", access, "|", message)
	frappe.set_user("Administrator")


def admin_api():
	"""Whitelisted update_course_access: moderator works, student is denied."""
	from lms.lms.utils import update_course_access

	frappe.set_user("Administrator")
	try:
		result = update_course_access(PAID_COURSE, STUDENT, 1)
		print("admin grant:", result)
	except Exception as exc:
		print("admin grant FAILED:", exc)

	frappe.set_user(STUDENT)
	try:
		update_course_access(PAID_COURSE, STUDENT, 1)
		print("STUDENT GRANT ALLOWED (BUG)")
	except Exception as exc:
		print("student grant rejected:", exc)
	frappe.set_user("Administrator")
	update_course_access(PAID_COURSE, STUDENT, 0)
	frappe.db.commit()
	print("revoked after test")


def outline_gate():
	"""get_course_outline raises for an enrolled-but-inactive member (expired),
	while active members and visitors still get the outline."""
	from lms.lms.utils import get_course_access, get_course_outline

	frappe.set_user(STUDENT)
	print("expired access:", get_course_access(PAID_COURSE)["reason"])
	try:
		outline = get_course_outline(PAID_COURSE)
		print("OUTLINE RETURNED (BUG):", len(outline), "chapters")
	except Exception as exc:
		print("outline rejected for expired member:", exc)
	# Active member (bob was upgraded earlier on the paid course) → outline allowed.
	frappe.set_user("demo.alice@example.com")
	print("active featured member outline allowed:", bool(get_course_outline("sample-course")))
	frappe.set_user("Guest")
	print("guest outline allowed:", bool(get_course_outline("a-guide-to-frappe-learning")))
	frappe.set_user("Administrator")


def paywall_flows():
	"""raise_paywall_if_needed now covers Paid courses (expired bob) and stays
	silent for active members."""
	from lms.lms.utils import raise_paywall_if_needed

	frappe.set_user(STUDENT)
	try:
		raise_paywall_if_needed(PAID_COURSE)
		print("paywall did NOT raise (BUG)")
	except Exception as exc:
		print("paywall raised for expired paid member:", exc)
	frappe.set_user("demo.alice@example.com")
	try:
		raise_paywall_if_needed("sample-course")
		print("paywall skipped for active featured member — ok")
	except Exception as exc:
		print("paywall raised for ACTIVE member (BUG):", exc)
	frappe.set_user("Administrator")


def paywall_flows():
	"""Quiz/assignment/cert paywall now covers Paid courses (expired bob)."""
	from lms.lms.utils import raise_paywall_if_needed

	frappe.set_user(STUDENT)
	try:
		raise_paywall_if_needed(PAID_COURSE)
		print("paywall did NOT raise (BUG)")
	except Exception as exc:
		print("paywall raised for expired paid member:", exc)
	frappe.set_user("demo.alice@example.com")
	try:
		raise_paywall_if_needed("sample-course")
		print("paywall skipped for active featured member — ok")
	except Exception as exc:
		print("paywall raised for ACTIVE member (BUG):", exc)
	frappe.set_user("Administrator")


def verify():
	"""Access verdicts for the demo student on the paid course."""
	from lms.lms.utils import get_course_access

	access = get_course_access(PAID_COURSE, STUDENT)
	params = dict(
		course=PAID_COURSE,
		student=STUDENT,
		enrolled=bool(frappe.db.exists("LMS Enrollment", {"course": PAID_COURSE, "member": STUDENT})),
		admin_unlocked=frappe.db.get_value(
			"LMS Enrollment", {"course": PAID_COURSE, "member": STUDENT}, "admin_unlocked"
		),
	)
	params.update(access)
	for key, value in params.items():
		print(f"{key}: {value}")


def state():
	"""Snapshot of paid courses and demo student state."""
	from lms.lms.utils import get_course_access

	for row in frappe.get_all(
		"LMS Course",
		filters={"course_type": "Paid"},
		fields=["name", "title", "paid_course", "course_price"],
	):
		print(
			f"{row.name} | price={row.course_price} | paid_course={row.paid_course} "
			f"| access={get_course_access(row.name, STUDENT)}"
		)

	enrollments = frappe.get_all(
		"LMS Enrollment", filters={"member": STUDENT}, fields=["course", "admin_unlocked"]
	)
	print("student enrollments:", enrollments)
	payments = frappe.get_all(
		"LMS Payment",
		filters={"member": STUDENT},
		fields=["name", "payment_for_document", "payment_received", "creation"],
		order_by="creation desc",
	)
	print("student payments:", payments)
	access = get_course_access(PAID_COURSE, STUDENT)
	print(f"access on {PAID_COURSE}:", access)


def purge():
	frappe.set_user("Administrator")
	frappe.db.sql(
		"DELETE FROM `tabLMS Payment` WHERE member=%s AND payment_for_document_type='LMS Course' AND payment_for_document=%s",
		(STUDENT, PAID_COURSE),
	)
	frappe.db.sql("DELETE FROM `tabLMS Enrollment` WHERE member=%s AND course=%s", (STUDENT, PAID_COURSE))
	frappe.db.commit()
	print("purged enrollment + payments for", STUDENT)
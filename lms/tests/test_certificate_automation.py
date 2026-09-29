"""Tests for automatic certificate generation across the four levels.

The behaviour under test is the contract the feature promises: each level is
gated by its own persisted toggle, issuance is idempotent under retries and
races, a public ID is what leaves the server, and revocation keeps history.
"""

from io import BytesIO
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from lms.lms.certificate_automation import (
	build_certificate_context,
	issue_all_due_certificates,
	issue_due_certificates,
	render_certificate_html,
)
from lms.lms.doctype.lms_certificate.lms_certificate import (
	get_certificate_by_public_id,
	get_certificate_identity_key,
	is_certified,
)
from lms.lms.test_helpers import BaseTestUtils

TOGGLES = (
	"enable_course_certificates",
	"enable_chapter_certificates",
	"enable_lesson_certificates",
	"enable_unit_certificates",
)

REQUIRED_PLACEHOLDERS = (
	"STUDENT_NAME",
	"STUDENT_ID",
	"COURSE_NAME",
	"CHAPTER_NAME",
	"UNIT_NAME",
	"LESSON_NAME",
	"COMPLETION_DATE",
	"ISSUE_DATE",
	"CERTIFICATE_ID",
	"ORGANIZATION_NAME",
	"CERTIFIED_BY",
	"AUTHORIZED_BY",
	"DESIGNATION",
	"INSTRUCTOR_NAME",
	"GRADE",
	"SCORE",
	"DURATION",
	"VERIFICATION_URL",
)


def _minimal_pdf():
	"""A real, valid one-page PDF, for tests that stub out the PDF converter.

	Frappe screens every stored file with pypdf to reject PDFs carrying embedded
	JavaScript, so a placeholder byte string is not enough to exercise the
	attachment path.
	"""
	from pypdf import PdfWriter

	writer = PdfWriter()
	writer.add_blank_page(width=200, height=200)
	buffer = BytesIO()
	writer.write(buffer)
	return buffer.getvalue()


class TestCertificateAutomation(BaseTestUtils):
	def setUp(self):
		super().setUp()
		self._saved_settings = {
			toggle: frappe.db.get_single_value("LMS Settings", toggle) for toggle in TOGGLES
		}

		self.student = self._create_user(
			"certstudent@example.com", "Cert", "Student", ["LMS Student"]
		)
		self.other_student = self._create_user(
			"certother@example.com", "Other", "Student", ["LMS Student"]
		)
		self.instructor = self._create_user(
			"certinstructor@example.com", "Cert", "Instructor", ["Course Creator"]
		)

		self.course = self._create_course(
			title="Certificate Automation Course", instructor=self.instructor.email
		)
		self.chapter = self._create_chapter("Certificate Chapter", self.course.name)
		self._create_chapter_reference(self.course.name, self.chapter.name)

		# A standalone lesson, plus a lesson that owns two units. Together they
		# exercise Lesson, Unit, Chapter and Course completion independently.
		self.standalone_lesson = self._create_lesson(
			"Standalone Lesson", self.chapter.name, self.course.name
		)
		self.unit_lesson = self._create_lesson(
			"Lesson With Units", self.chapter.name, self.course.name
		)
		self.unit_one = self._create_unit("Unit One", self.unit_lesson)
		self.unit_two = self._create_unit("Unit Two", self.unit_lesson)

		for lesson in (
			self.standalone_lesson,
			self.unit_lesson,
			self.unit_one,
			self.unit_two,
		):
			self._create_lesson_reference(self.chapter.name, lesson.name)

		self._create_enrollment(self.student.email, self.course.name)
		self._create_enrollment(self.other_student.email, self.course.name)
		self.set_toggles()

	def tearDown(self):
		# Certificates are created by the service, not by a test helper, so
		# `cleanup_items` never learns about them. Without this they would leak
		# into the next test in the run and every count-based assertion would see
		# rows it did not create. Scoped to this test's course and students so
		# real site data is never touched.
		for member in (self.student.email, self.other_student.email):
			for name in frappe.get_all(
				"LMS Certificate",
				filters={"course": self.course.name, "member": member},
				pluck="name",
			):
				frappe.delete_doc(
					"LMS Certificate", name, ignore_permissions=True, force=True
				)

		for toggle, value in self._saved_settings.items():
			frappe.db.set_single_value("LMS Settings", toggle, value)
		frappe.clear_cache(doctype="LMS Settings")
		super().tearDown()

	# -- helpers ---------------------------------------------------------

	def set_toggles(self, **values):
		for toggle in TOGGLES:
			frappe.db.set_single_value("LMS Settings", toggle, int(values.get(toggle, 0)))
		frappe.clear_cache(doctype="LMS Settings")

	def _create_unit(self, title, parent_lesson):
		lesson = frappe.new_doc("Course Lesson")
		lesson.update(
			{
				"course": self.course.name,
				"chapter": self.chapter.name,
				"parent_lesson": parent_lesson.name,
				"title": title,
				"content": '{"blocks":[],"version":"2.29.0"}',
			}
		)
		lesson.save()
		self.cleanup_items.append(("Course Lesson", lesson.name))
		return lesson

	def complete(self, lesson):
		# The shared helper filters `LMS Course Progress` by `lesson`, and Frappe
		# rejects a Document as a filter value, so pass the link target.
		self._create_lesson_progress(
			self.student.email, self.course.name, lesson.name or lesson
		)

	def complete_all(self):
		for lesson in (
			self.standalone_lesson,
			self.unit_lesson,
			self.unit_one,
			self.unit_two,
		):
			self.complete(lesson)

	def complete_all_and_issue(self):
		"""Complete each lesson and run the service after each, as production does.

		Each lesson completion is its own request and enqueues its own job scoped
		to that lesson, so the order below is what the assertions are written
		against: the last lesson is the one that tips the chapter and the course
		over their completion threshold.
		"""
		for lesson in (
			self.standalone_lesson,
			self.unit_one,
			self.unit_two,
			self.unit_lesson,
		):
			self.complete(lesson)
			self.run_service(lesson.name)

	def run_service(self, lesson=None):
		"""Run the service with PDF rendering stubbed out.

		PDF generation needs wkhtmltopdf, which is not part of a unit test run; the
		rendering itself is covered by the placeholder tests below.
		"""
		with patch("lms.lms.certificate_automation.generate_certificate_pdf"):
			return issue_due_certificates(self.course.name, self.student.email, lesson)

	def run_sweep(self):
		"""Full-course backfill with PDF rendering stubbed out."""
		with patch("lms.lms.certificate_automation.generate_certificate_pdf"):
			return issue_all_due_certificates(self.course.name, self.student.email)

	def certificates_for(self, member=None, certificate_type=None):
		filters = {"member": member or self.student.email, "course": self.course.name}
		if certificate_type:
			filters["certificate_type"] = certificate_type
		return frappe.get_all(
			"LMS Certificate",
			filters=filters,
			fields=["name", "certificate_id", "status", "certificate_type", "lesson_title"],
		)

	# -- independent toggles (the 8 on/off combinations) ----------------

	def test_lesson_certificate_issued_when_lesson_toggle_on(self):
		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		self.run_service(self.standalone_lesson.name)

		issued = self.certificates_for(certificate_type="Lesson")
		self.assertEqual(len(issued), 1)
		self.assertEqual(issued[0].status, "Valid")

	def test_no_lesson_certificate_when_lesson_toggle_off(self):
		self.set_toggles(enable_lesson_certificates=0)
		self.complete(self.standalone_lesson)
		self.run_service(self.standalone_lesson.name)
		self.assertEqual(len(self.certificates_for(certificate_type="Lesson")), 0)

	def test_unit_certificate_issued_when_unit_toggle_on(self):
		self.set_toggles(enable_unit_certificates=1)
		self.complete(self.unit_one)
		self.run_service(self.unit_one.name)

		issued = self.certificates_for(certificate_type="Unit")
		self.assertEqual(len(issued), 1)

	def test_no_unit_certificate_when_unit_toggle_off(self):
		self.set_toggles(enable_unit_certificates=0)
		self.complete(self.unit_one)
		self.run_service(self.unit_one.name)
		self.assertEqual(len(self.certificates_for(certificate_type="Unit")), 0)

	def test_chapter_certificate_issued_when_chapter_toggle_on(self):
		self.set_toggles(enable_chapter_certificates=1)
		self.complete_all_and_issue()

		issued = self.certificates_for(certificate_type="Chapter")
		self.assertEqual(len(issued), 1)
		self.assertEqual(frappe.db.get_value("LMS Certificate", issued[0].name, "chapter"), self.chapter.name)

	def test_no_chapter_certificate_while_chapter_incomplete(self):
		self.set_toggles(enable_chapter_certificates=1)
		self.complete(self.standalone_lesson)
		self.run_service(self.standalone_lesson.name)
		self.assertEqual(len(self.certificates_for(certificate_type="Chapter")), 0)

	def test_course_certificate_issued_when_course_toggle_on(self):
		self.set_toggles(enable_course_certificates=1)
		self.complete_all_and_issue()
		self.assertEqual(len(self.certificates_for(certificate_type="Course")), 1)

	def test_no_course_certificate_when_course_toggle_off(self):
		self.set_toggles(enable_course_certificates=0)
		self.complete_all_and_issue()
		self.assertEqual(len(self.certificates_for(certificate_type="Course")), 0)

	def test_toggling_one_level_does_not_affect_another(self):
		"""Lesson ON with Course OFF must issue the lesson and nothing else."""
		self.set_toggles(enable_lesson_certificates=1, enable_course_certificates=0)
		self.complete_all_and_issue()

		self.assertEqual(len(self.certificates_for(certificate_type="Lesson")), 2)
		self.assertEqual(len(self.certificates_for(certificate_type="Course")), 0)
		self.assertEqual(len(self.certificates_for(certificate_type="Chapter")), 0)
		self.assertEqual(len(self.certificates_for(certificate_type="Unit")), 0)

	def test_all_levels_on_issue_each_once(self):
		self.set_toggles(**{toggle: 1 for toggle in TOGGLES})
		self.complete_all_and_issue()

		self.assertEqual(len(self.certificates_for(certificate_type="Lesson")), 2)
		self.assertEqual(len(self.certificates_for(certificate_type="Unit")), 2)
		self.assertEqual(len(self.certificates_for(certificate_type="Chapter")), 1)
		self.assertEqual(len(self.certificates_for(certificate_type="Course")), 1)

	# -- idempotency -----------------------------------------------------

	def test_repeated_issuance_returns_the_same_certificate(self):
		self.set_toggles(**{toggle: 1 for toggle in TOGGLES})
		self.complete_all_and_issue()
		first = sorted(row["name"] for row in self.certificates_for())
		self.assertEqual(len(first), 6)

		# Replaying the same completion, then sweeping, then the admin backfill:
		# none of them may create a second certificate for anything.
		self.run_service(self.unit_two.name)
		self.run_service()
		self.run_sweep()

		self.assertEqual(first, sorted(row["name"] for row in self.certificates_for()))

	def test_duplicate_identity_is_rejected_by_the_database(self):
		"""The unique index, not just the lookup, is what prevents duplicates."""
		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		issued = self.run_service(self.standalone_lesson.name)
		certificate = frappe.get_doc("LMS Certificate", issued[0].name)

		duplicate = frappe.copy_doc(certificate)
		duplicate.name = None
		# Clear the public ID so the copy gets a fresh one, leaving identity_key
		# as the only remaining collision.
		duplicate.certificate_id = None
		duplicate.flags.skip_duplicate_certificate = True
		duplicate.flags.skip_certification_criteria = True

		with self.assertRaises((frappe.UniqueValidationError, frappe.DuplicateEntryError)):
			duplicate.insert(ignore_permissions=True)

	def test_identity_key_separates_levels_for_the_same_entity(self):
		keys = {
			get_certificate_identity_key(
				member="a@example.com",
				course="course",
				certificate_type=certificate_type,
				chapter="chapter",
				lesson="lesson",
			)
			for certificate_type in ("Course", "Chapter", "Lesson", "Unit")
		}
		self.assertEqual(len(keys), 4)

	def test_backfill_is_idempotent(self):
		self.set_toggles(**{toggle: 1 for toggle in TOGGLES})
		self.complete_all_and_issue()
		first = len(self.certificates_for())
		self.run_sweep()
		self.assertEqual(len(self.certificates_for()), first)

	# -- isolation -------------------------------------------------------

	def test_certificates_are_isolated_per_student_and_course(self):
		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		self.run_service(self.standalone_lesson.name)

		other_course = self._create_course(
			title="Second Certificate Course", instructor=self.instructor.email
		)

		self.assertEqual(len(self.certificates_for(self.student.email)), 1)
		self.assertEqual(len(self.certificates_for(self.other_student.email)), 0)
		self.assertEqual(
			len(
				frappe.get_all(
					"LMS Certificate",
					filters={"member": self.student.email, "course": other_course.name},
					pluck="name",
				)
			),
			0,
		)

	def test_no_certificate_for_a_member_without_enrollment(self):
		self.set_toggles(**{toggle: 1 for toggle in TOGGLES})
		self.complete_all_and_issue()
		frappe.delete_doc("LMS Enrollment", self._enrollment_name(self.other_student.email))

		with patch("lms.lms.certificate_automation.generate_certificate_pdf"):
			issue_due_certificates(self.course.name, self.other_student.email)
			issue_all_due_certificates(self.course.name, self.other_student.email)

		self.assertEqual(len(self.certificates_for(self.other_student.email)), 0)

	def _enrollment_name(self, member):
		return frappe.db.get_value(
			"LMS Enrollment", {"course": self.course.name, "member": member}, "name"
		)

	# -- public identity -------------------------------------------------

	def test_public_certificate_id_format_and_resolution(self):
		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		issued = self.run_service(self.standalone_lesson.name)
		row = frappe.db.get_value(
			"LMS Certificate", issued[0].name, ["name", "certificate_id"], as_dict=True
		)

		self.assertRegex(row.certificate_id, r"^CERT-\d{4}-\d{6}$")
		self.assertNotEqual(row.certificate_id, row.name)
		self.assertEqual(get_certificate_by_public_id(row.certificate_id), row.name)

	def test_public_ids_are_unique_across_certificates(self):
		self.set_toggles(**{toggle: 1 for toggle in TOGGLES})
		self.complete_all_and_issue()

		ids = [row.certificate_id for row in self.certificates_for()]
		self.assertEqual(len(ids), 6)
		self.assertEqual(len(ids), len(set(ids)))

		# Uniqueness has to hold against every other row in the table, not just
		# the ones this test created, so that is checked per ID rather than by
		# counting the whole table (which would depend on unrelated site data).
		for certificate_id in ids:
			self.assertEqual(
				frappe.db.count("LMS Certificate", {"certificate_id": certificate_id}),
				1,
				f"{certificate_id} is not unique",
			)

	def test_is_certified_ignores_other_levels_and_revoked(self):
		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		self.run_service(self.standalone_lesson.name)

		# A Lesson certificate must not make the course look certified.
		self.assertFalse(self._is_certified_as_student())

		self.set_toggles(enable_course_certificates=1)
		self.complete_all_and_issue()
		certificate = self.certificates_for(certificate_type="Course")[0]
		self.assertTrue(self._is_certified_as_student())

		certificate_doc = frappe.get_doc("LMS Certificate", certificate.name)
		certificate_doc.flags.allow_revoke = True
		certificate_doc.status = "Revoked"
		certificate_doc.save(ignore_permissions=True)
		self.assertFalse(self._is_certified_as_student())

	def _is_certified_as_student(self):
		"""`is_certified` is scoped to the session user, which a test run leaves
		as Administrator, so the student has to be impersonated for the answer to
		be about them at all."""
		frappe.set_user(self.student.email)
		try:
			return is_certified(self.course.name)
		finally:
			frappe.set_user("Administrator")

	# -- revocation and regeneration -------------------------------------

	def test_revocation_keeps_history_and_records_who_revoked(self):
		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		issued = self.run_service(self.standalone_lesson.name)

		doc = frappe.get_doc("LMS Certificate", issued[0].name)
		certificate_id = doc.certificate_id
		doc.flags.allow_revoke = True
		doc.status = "Revoked"
		doc.revocation_reason = "Issued in error"
		doc.save(ignore_permissions=True)
		doc.reload()

		self.assertEqual(doc.status, "Revoked")
		self.assertEqual(doc.revocation_reason, "Issued in error")
		self.assertTrue(doc.revoked_on)
		self.assertTrue(doc.revoked_by)
		self.assertTrue(frappe.db.exists("LMS Certificate", issued[0].name))
		self.assertEqual(doc.certificate_id, certificate_id)

	def test_only_privileged_roles_can_revoke(self):
		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		issued = self.run_service(self.standalone_lesson.name)

		frappe.set_user(self.student.email)
		try:
			doc = frappe.get_doc("LMS Certificate", issued[0].name)
			doc.status = "Revoked"
			with self.assertRaises(frappe.PermissionError):
				doc.save()
		finally:
			frappe.set_user("Administrator")

	def test_revocation_hides_the_pdf_but_keeps_the_history_readable(self):
		"""Revocation is enforced at the permission layer, not just in the API.

		Every route that can serve the document goes through the DocType
		permission hook, so that is where "revoked means unprintable" has to live.
		"""
		from lms.lms.doctype.lms_certificate.lms_certificate import (
			has_permission,
			has_website_permission,
		)

		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		issued = self.run_service(self.standalone_lesson.name)
		doc = frappe.get_doc("LMS Certificate", issued[0].name)
		doc.published = 1
		doc.flags.allow_revoke = True
		doc.status = "Revoked"
		doc.save(ignore_permissions=True)
		doc.reload()

		# `read` is what decides whether the stored PDF can be served, so it is
		# refused too - see test_revoked_certificate_pdf_is_not_downloadable.
		self.assertFalse(has_permission(doc, "read", self.student.email))
		# ...as are printing and emailing.
		self.assertFalse(has_permission(doc, "print", self.student.email))
		self.assertFalse(has_permission(doc, "email", self.student.email))
		self.assertFalse(has_website_permission(doc, "print", self.student.email))
		# Not even the owner, who is otherwise allowed everything on their own
		# document. An auto-issued certificate is owned by Administrator, so
		# reassign to the student to exercise the owner branch for real.
		doc.owner = self.student.email
		self.assertFalse(has_permission(doc, "read", self.student.email))
		self.assertFalse(has_permission(doc, "print", self.student.email))
		# The website record page still shows the history, so the revocation and
		# its reason remain auditable.
		self.assertTrue(has_website_permission(doc, "read", self.student.email))
		# Administrators keep the audit trail and can still export it.
		self.assertTrue(has_permission(doc, "read", "Administrator"))
		self.assertTrue(has_permission(doc, "print", "Administrator"))

	def test_revocation_keeps_the_certificate_listed_and_verifiable(self):
		"""Hiding the PDF must not erase the record from any surface.

		The permission hook above refuses `read`, so the surfaces that owe the
		student their history have to keep working: their own certificate centre
		and public verification.
		"""
		from lms.lms.api import get_my_certificates, verify_certificate

		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		issued = self.run_service(self.standalone_lesson.name)
		doc = frappe.get_doc("LMS Certificate", issued[0].name)
		doc.flags.allow_revoke = True
		doc.status = "Revoked"
		doc.save(ignore_permissions=True)

		frappe.set_user(self.student.email)
		try:
			mine = {row["certificate_id"] for row in get_my_certificates()}
			self.assertIn(
				doc.certificate_id, mine, "a revoked certificate must stay in the holder's list"
			)
		finally:
			frappe.set_user("Administrator")

		# Public verification must still report it, otherwise a revoked
		# certificate would be indistinguishable from one that never existed.
		public = verify_certificate(doc.certificate_id)
		self.assertTrue(public["found"])
		self.assertEqual(public["status"], "Revoked")

	def test_revoked_certificate_pdf_is_not_downloadable(self):
		"""The stored attachment itself must refuse to serve a revoked PDF.

		`/private/files/<file>` resolves through `File.is_downloadable()`, which
		defers to the attached document's `read` permission. A test that only
		exercises the certificate API would pass while a revoked PDF stayed
		fetchable by anyone holding the URL, which is exactly the bug this
		locks down.
		"""
		from lms.lms.certificate_automation import generate_certificate_pdf

		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		issued = self.run_service(self.standalone_lesson.name)
		doc = frappe.get_doc("LMS Certificate", issued[0].name)

		with (
			patch("lms.lms.certificate_automation.render_certificate_html", return_value="<html></html>"),
			patch("frappe.utils.pdf.get_pdf", return_value=_minimal_pdf()),
		):
			generate_certificate_pdf(doc.name)
		doc.reload()
		self.assertTrue(doc.pdf, "the PDF must have been stored before it can be gated")
		file = frappe.get_doc("File", {"file_url": doc.pdf, "attached_to_name": doc.name})

		frappe.set_user(self.student.email)
		try:
			self.assertTrue(
				file.is_downloadable(), "a valid certificate's PDF must be downloadable by its holder"
			)
		finally:
			frappe.set_user("Administrator")

		doc.flags.allow_revoke = True
		doc.status = "Revoked"
		doc.save(ignore_permissions=True)

		frappe.set_user(self.student.email)
		try:
			self.assertFalse(
				file.is_downloadable(), "a revoked certificate's PDF must not be served to its holder"
			)
		finally:
			frappe.set_user("Administrator")

	def test_regeneration_preserves_the_logical_identity(self):
		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		issued = self.run_service(self.standalone_lesson.name)
		doc = frappe.get_doc("LMS Certificate", issued[0].name)
		certificate_id = doc.certificate_id

		from lms.lms.certificate_automation import generate_certificate_pdf

		# wkhtmltopdf is not part of a unit-test run, so the PDF converter is
		# stubbed; the File attachment and the document repointing are what this
		# test is about. Frappe parses the stored bytes with pypdf to screen them
		# for embedded JavaScript, so the stub has to return a genuinely valid
		# PDF rather than a placeholder string.
		with (
			patch("lms.lms.certificate_automation.render_certificate_html", return_value="<html></html>"),
			patch("frappe.utils.pdf.get_pdf", return_value=_minimal_pdf()),
		):
			generate_certificate_pdf(doc.name)
		doc.reload()

		self.assertEqual(doc.certificate_id, certificate_id)
		self.assertEqual(doc.regeneration_count, 1)
		self.assertTrue(doc.pdf)
		self.assertTrue(doc.last_generated_on)

		# The stored file is attached to the `pdf` field, which is what scopes a
		# later regeneration to its own output and leaves admin uploads alone.
		attached = frappe.get_all(
			"File",
			filters={
				"attached_to_doctype": "LMS Certificate",
				"attached_to_name": doc.name,
				"attached_to_field": "pdf",
			},
			pluck="name",
		)
		self.assertEqual(len(attached), 1)

	# -- placeholders ----------------------------------------------------

	def test_every_documented_placeholder_resolves(self):
		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		issued = self.run_service(self.standalone_lesson.name)
		doc = frappe.get_doc("LMS Certificate", issued[0].name)

		context = build_certificate_context(doc)
		for placeholder in REQUIRED_PLACEHOLDERS:
			self.assertIn(placeholder, context, f"{placeholder} is not exposed")
			self.assertIsInstance(context[placeholder], str)

		self.assertEqual(context["STUDENT_NAME"], self.student.full_name)
		self.assertEqual(context["STUDENT_ID"], self.student.email)
		self.assertTrue(context["VERIFICATION_URL"].endswith(doc.certificate_id))

	def test_rendered_certificate_has_no_unresolved_tokens(self):
		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		issued = self.run_service(self.standalone_lesson.name)
		doc = frappe.get_doc("LMS Certificate", issued[0].name)

		html = render_certificate_html(doc)
		self.assertNotIn("{{", html)
		self.assertNotIn("{%", html)

	def test_every_certificate_carries_its_own_id_and_verify_url(self):
		"""A credential has to be independently checkable from the page itself.

		The public ID and the verification link used to be tied to QR-code
		availability, so a site without the optional `qrcode` package silently
		printed a certificate with nothing to verify and nothing to tell it apart
		from another.
		"""
		self.set_toggles(**{toggle: 1 for toggle in TOGGLES})
		self.complete_all_and_issue()

		certificates = self.certificates_for()
		self.assertGreater(len(certificates), 1)

		for row in certificates:
			doc = frappe.get_doc("LMS Certificate", row.name)
			html = render_certificate_html(doc)
			with self.subTest(certificate_type=row.certificate_type):
				self.assertIn(doc.certificate_id, html)
				self.assertIn(f"/verify/certificate/{doc.certificate_id}", html)

	def test_certificates_at_different_levels_render_differently(self):
		"""Distinct output per certificate, or Frappe dedupes the stored files.

		`save_file` keys its content hash and reuses an existing row for identical
		bytes, so two certificates that render identically end up sharing one
		physical file: regenerating or deleting either one would break the other.
		"""
		self.set_toggles(**{toggle: 1 for toggle in TOGGLES})
		self.complete_all_and_issue()

		rendered = {}
		for row in self.certificates_for():
			doc = frappe.get_doc("LMS Certificate", row.name)
			rendered[doc.certificate_id] = render_certificate_html(doc)

		self.assertEqual(len(rendered), len(set(rendered.values())))

	def test_certificate_wording_reflects_the_level_awarded(self):
		"""A lesson certificate must not claim the whole course was completed."""
		self.set_toggles(enable_lesson_certificates=1, enable_course_certificates=1)
		self.complete_all_and_issue()

		lesson = next(
			row
			for row in self.certificates_for(certificate_type="Lesson")
			if row.lesson_title == self.standalone_lesson.title
		)
		lesson_html = render_certificate_html(frappe.get_doc("LMS Certificate", lesson.name))
		self.assertIn(self.standalone_lesson.title, lesson_html)
		self.assertNotIn("including all required assessments", lesson_html)

		course_html = render_certificate_html(
			frappe.get_doc(
				"LMS Certificate", self.certificates_for(certificate_type="Course")[0].name
			)
		)
		self.assertIn("including all required assessments", course_html)

	# -- API security ----------------------------------------------------

	def test_student_only_sees_their_own_certificates(self):
		from lms.lms.api import get_my_certificates

		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		self.run_service(self.standalone_lesson.name)

		mine = {row["certificate_id"] for row in self.certificates_for()}
		other = frappe.get_all(
			"LMS Certificate",
			filters={"member": self.other_student.email},
			pluck="certificate_id",
		)

		frappe.set_user(self.student.email)
		try:
			returned = get_my_certificates()
		finally:
			frappe.set_user("Administrator")

		returned_ids = {row["certificate_id"] for row in returned}
		self.assertEqual(returned_ids, mine)
		self.assertFalse(returned_ids & set(other))
		# The holder's own identity is never echoed back by the public payload.
		self.assertFalse(any("member" in row for row in returned))

	def test_public_verification_does_not_expose_private_data(self):
		from lms.lms.api import verify_certificate

		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		issued = self.run_service(self.standalone_lesson.name)
		certificate_id = frappe.db.get_value(
			"LMS Certificate", issued[0].name, "certificate_id"
		)

		frappe.set_user("Guest")
		try:
			result = verify_certificate(certificate_id)
			missing = verify_certificate("CERT-0000-000000")
		finally:
			frappe.set_user("Administrator")

		self.assertTrue(result["found"])
		self.assertEqual(result["certificate_id"], certificate_id)
		self.assertFalse(missing["found"])

		serialized = repr(result)
		self.assertNotIn(self.student.email, serialized)
		self.assertNotIn(issued[0].name, serialized)
		for private_field in ("member", "pdf", "evaluator", "template"):
			self.assertNotIn(private_field, result)

	def test_revoked_certificate_cannot_be_downloaded(self):
		from lms.lms.api import get_certificate_pdf_url

		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		issued = self.run_service(self.standalone_lesson.name)
		doc = frappe.get_doc("LMS Certificate", issued[0].name)
		doc.flags.allow_revoke = True
		doc.status = "Revoked"
		doc.save(ignore_permissions=True)

		frappe.set_user(self.student.email)
		try:
			with self.assertRaises(frappe.PermissionError):
				get_certificate_pdf_url(doc.certificate_id)
		finally:
			frappe.set_user("Administrator")

	def test_student_cannot_read_another_students_certificate(self):
		from lms.lms.api import get_certificate

		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		issued = self.run_service(self.standalone_lesson.name)
		certificate_id = frappe.db.get_value(
			"LMS Certificate", issued[0].name, "certificate_id"
		)

		frappe.set_user(self.other_student.email)
		try:
			with self.assertRaises(frappe.PermissionError):
				get_certificate(certificate_id)
		finally:
			frappe.set_user("Administrator")

	def test_student_cannot_revoke_a_certificate(self):
		from lms.lms.api import revoke_certificate

		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		issued = self.run_service(self.standalone_lesson.name)
		certificate_id = frappe.db.get_value(
			"LMS Certificate", issued[0].name, "certificate_id"
		)

		frappe.set_user(self.student.email)
		try:
			with self.assertRaises(frappe.PermissionError):
				revoke_certificate(certificate_id)
		finally:
			frappe.set_user("Administrator")

	# -- template preview -------------------------------------------------

	def test_preview_renders_every_level_without_creating_anything(self):
		"""The preview must never issue, so a course can be checked while empty."""
		from lms.lms.api import preview_certificate_template

		before = frappe.db.count("LMS Certificate")

		for level in ("Course", "Chapter", "Lesson", "Unit"):
			out = preview_certificate_template(self.course.name, level)
			self.assertTrue(out["html"].strip(), f"{level} preview rendered nothing")
			self.assertEqual(out["certificate_type"], level)

		self.assertEqual(
			frappe.db.count("LMS Certificate"),
			before,
			"preview created LMS Certificate rows",
		)

	def test_preview_fills_in_the_course_and_a_sample_learner(self):
		from lms.lms.api import PREVIEW_MEMBER_NAME, preview_certificate_template

		course = preview_certificate_template(self.course.name, "Course")
		self.assertIn("Certificate Automation Course", course["html"])
		self.assertIn(PREVIEW_MEMBER_NAME, course["html"])

		# The level placeholders are only meaningful if the preview points at a
		# real entity of this course rather than an empty string. Any top-level
		# lesson is a valid choice, so the invariant is "a lesson of this course
		# that is not itself a unit".
		chapter = preview_certificate_template(self.course.name, "Chapter")
		self.assertEqual(chapter["chapter_title"], self.chapter.title)

		lesson = preview_certificate_template(self.course.name, "Lesson")
		self.assertNotIn(lesson["lesson_title"], {self.unit_one.title, self.unit_two.title})
		self.assertIn(lesson["lesson_title"], {self.standalone_lesson.title, self.unit_lesson.title})

		unit = preview_certificate_template(self.course.name, "Unit")
		self.assertIn(unit["lesson_title"], {self.unit_one.title, self.unit_two.title})

	def test_preview_never_shows_a_real_student(self):
		"""A preview is reachable by any instructor, so it must stay synthetic."""
		from lms.lms.api import preview_certificate_template

		self.set_toggles(enable_lesson_certificates=1)
		self.complete(self.standalone_lesson)
		self.run_service(self.standalone_lesson.name)

		html = preview_certificate_template(self.course.name, "Lesson")["html"]
		self.assertNotIn(self.student.email, html)
		self.assertNotIn(self.other_student.email, html)
		self.assertNotIn("Cert Student", html)

	def test_preview_output_has_no_unresolved_template_tokens(self):
		"""A Print Format that indexes a missing lookup used to leak a raw
		`{{ no such element }}` string into the rendered credential."""
		from lms.lms.api import preview_certificate_template

		for level in ("Course", "Chapter", "Lesson", "Unit"):
			html = preview_certificate_template(self.course.name, level)["html"]
			self.assertNotIn("no such element", html, f"{level} leaked a Jinja error")
			self.assertNotIn("Undefined", html, f"{level} leaked an Undefined value")

	def test_preview_falls_back_to_the_effective_template(self):
		"""A blank selection previews whatever issuance would actually use."""
		from lms.lms.api import preview_certificate_template

		out = preview_certificate_template(self.course.name, "Course")
		self.assertTrue(
			out["template"],
			"preview resolved no template at all",
		)
		self.assertTrue(
			frappe.db.exists("Print Format", out["template"]),
			"preview resolved a template that does not exist",
		)

	def test_preview_uses_the_pending_unsaved_selection(self):
		"""The point of the preview is to judge a choice before saving it."""
		from lms.lms.api import preview_certificate_template

		default = preview_certificate_template(self.course.name, "Course")["template"]
		frappe.db.set_value(
			"LMS Course", self.course.name, "course_certificate_template", default
		)
		try:
			frappe.set_value(
				"LMS Course", self.course.name, "course_certificate_template", ""
			)
			self.assertEqual(
				preview_certificate_template(self.course.name, "Course")["template"],
				default,
				"a blank course override did not fall back to the default template",
			)
		finally:
			frappe.db.set_value(
				"LMS Course", self.course.name, "course_certificate_template", None
			)

	def test_preview_refuses_a_template_from_another_doctype(self):
		"""Otherwise the endpoint would render any Print Format on the site."""
		from lms.lms.api import preview_certificate_template

		with self.assertRaises(frappe.PermissionError):
			preview_certificate_template(
				self.course.name, "Course", template="Administrator"
			)

	def test_preview_rejects_an_unknown_certificate_type(self):
		from lms.lms.api import preview_certificate_template

		with self.assertRaises(frappe.ValidationError):
			preview_certificate_template(self.course.name, "Semester")

	def test_preview_requires_permission_to_manage_the_course(self):
		from lms.lms.api import preview_certificate_template

		self._create_enrollment(self.student.email, self.course.name)
		frappe.set_user(self.student.email)
		try:
			with self.assertRaises(frappe.PermissionError):
				preview_certificate_template(self.course.name, "Course")
		finally:
			frappe.set_user("Administrator")

	def test_preview_works_for_the_courses_instructor(self):
		"""The block is rendered on the course form, so its own instructor
		must be able to use it without being a certificate admin."""
		from lms.lms.api import preview_certificate_template

		frappe.set_user(self.instructor.email)
		try:
			out = preview_certificate_template(self.course.name, "Course")
			self.assertIn("Certificate Automation Course", out["html"])
		finally:
			frappe.set_user("Administrator")

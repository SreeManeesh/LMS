# Copyright (c) 2021, FOSS United and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.email.doctype.email_template.email_template import get_email_template
from frappe.model.document import Document
from frappe.model.naming import make_autoname
from frappe.utils import nowdate
from frappe.utils.telemetry import capture

from lms.lms.utils import has_full_course_access

# Roles allowed to revoke a certificate or act on any member's certificate.
PRIVILEGED_ROLES = {"Moderator", "Course Creator", "Batch Evaluator"}


class LMSCertificate(Document):
	def before_validate(self):
		self.set_identity_key()
		self.set_certificate_status()

	def validate(self):
		self.validate_criteria()
		self.validate_duplicate_certificate()

	def autoname(self):
		self.name = make_autoname("hash", self.doctype)
		self.set_public_certificate_id()

	def set_public_certificate_id(self):
		"""Assign the public, human-readable certificate ID.

		The document `name` stays an opaque hash and is never shown to users. The
		public ID is the only identifier exposed in verification URLs, downloads and
		the API, so revoking or regenerating a certificate never invalidates links
		already handed out. Frappe's series is used so concurrent background jobs
		cannot collide on the same number.
		"""
		if self.get("certificate_id"):
			return
		self.certificate_id = make_autoname("CERT-.YYYY.-.######", doctype=self.doctype)

	def set_identity_key(self):
		"""Derive the natural key that makes issuance idempotent.

		One student may legitimately hold a Course, Chapter, Lesson and Unit
		certificate for the same course, so member+course (the historical
		duplicate check) is too coarse. This key is the column the unique index is
		built on, so it encodes exactly the tuple the feature promises: student +
		entity + certificate type + course/batch.
		"""
		self.identity_key = get_certificate_identity_key(
			member=self.member,
			course=self.course,
			batch_name=self.batch_name,
			certificate_type=self.certificate_type,
			chapter=self.chapter,
			lesson=self.lesson,
		)

	def set_certificate_status(self):
		if not self.status:
			self.status = "Valid"
		if self.status != "Revoked":
			return
		previous = self.get_doc_before_save()
		if previous and previous.status == "Revoked":
			return
		if not self.is_new() and not self.flags.get("allow_revoke") and not (
			PRIVILEGED_ROLES & set(frappe.get_roles())
		):
			frappe.throw(
				_("Only an administrator can revoke a certificate."), frappe.PermissionError
			)
		self.revoked_on = nowdate()
		self.revoked_by = frappe.session.user

	def after_insert(self):
		capture("certificate_issued", "lms")
		self.send_certification_email()

	def send_certification_email(self):
		outgoing_email_account = frappe.get_cached_value(
			"Email Account", {"default_outgoing": 1, "enable_outgoing": 1}, "name"
		)
		if outgoing_email_account or frappe.conf.get("mail_login"):
			self.send_mail()

	def send_mail(self):
		subject = _("Congratulations on getting certified!")
		template = "certification"
		custom_template = frappe.db.get_single_value("LMS Settings", "certification_template")

		args = {
			"member_name": self.member_name,
			"course_name": self.course,
			"course_title": frappe.db.get_value("LMS Course", self.course, "title"),
			"name": self.name,
			"template": self.template,
		}

		if custom_template:
			email_template = get_email_template(custom_template, args)
			subject = email_template.get("subject")
			content = email_template.get("message")
		frappe.sendmail(
			recipients=self.member,
			subject=subject,
			template=template if not custom_template else None,
			content=content if custom_template else None,
			args=args,
			header=[subject, "green"],
		)

	def validate_criteria(self):
		if self.flags.get("skip_certification_criteria"):
			return
		self.validate_role_of_owner()
		if self.batch_name:
			self.validate_batch_enrollment()
		elif self.course:
			self.validate_course_enrollment()

	def validate_role_of_owner(self):
		roles = frappe.get_roles()
		is_admin = any(role in roles for role in ["Moderator", "Course Creator", "Batch Evaluator"])
		if not self.course and not self.batch_name and not is_admin:
			frappe.throw(_("Course or Batch is required to issue a certificate."))

	def validate_batch_enrollment(self):
		if self.batch_name:
			is_enrolled = frappe.db.exists(
				"LMS Batch Enrollment", {"batch": self.batch_name, "member": self.member}
			)
			if not is_enrolled:
				frappe.throw(_("Certification cannot be issued as the member is not enrolled in this batch."))

	def validate_course_enrollment(self):
		if self.course:
			is_enrolled = frappe.db.exists("LMS Enrollment", {"course": self.course, "member": self.member})
			if not is_enrolled:
				frappe.throw(
					_("Certification cannot be issued as the member is not enrolled in this course.")
				)

			if not has_full_course_access(self.course, self.member):
				frappe.throw(
					_(
						"Certification cannot be issued as the upgrade payment for this Featured course has not been completed."
					),
					frappe.PermissionError,
				)

			completion_certificate = frappe.db.get_value("LMS Course", self.course, "enable_certification")
			if completion_certificate:
				progress = frappe.db.get_value(
					"LMS Enrollment", {"course": self.course, "member": self.member}, "progress"
				)
				if progress < 100:
					frappe.throw(
						_("Certification cannot be issued as the member has not completed the course.")
					)

	def validate_duplicate_certificate(self):
		"""Application-level duplicate guard.

		The authoritative race guard is the unique index on `identity_key`; this
		exists so a user-triggered duplicate gets a readable error instead of a
		raw IntegrityError. The automated issuance path sets
		`skip_duplicate_certificate` and relies on the index alone, so a retry
		after a race returns the already-issued certificate instead of erroring.
		"""
		if self.flags.get("skip_duplicate_certificate"):
			return
		duplicate = frappe.db.exists(
			"LMS Certificate",
			{"identity_key": self.identity_key, "name": ["!=", self.name]},
		)
		if duplicate:
			frappe.throw(
				_("A {0} certificate has already been issued to {1} for this.").format(
					frappe.bold(self.certificate_type or "Course"), frappe.bold(self.member_name)
				),
				frappe.UniqueValidationError,
			)

	def on_update(self):
		"""Keep the holder's explicit access grant in step with the status.

		The holder needs a share to reach their certificate document at all, but
		an explicit share outranks a controller permission denial: the denial is
		recorded by `get_doc_permissions`, and then `has_permission` falls through
		to `false_if_not_shared()`, which finds the share and grants access again.
		A share left in place after a revocation would therefore hand the PDF back
		through `/private/files/`. Withdrawing it is also the honest reading of
		"revoked" - the record and its history stay, the access grant goes - and
		`reinstate_certificate` puts the share back on the way to Valid.
		"""
		if self.status == "Revoked":
			frappe.share.remove(self.doctype, self.name, self.member)
			return
		frappe.share.add_docshare(
			self.doctype,
			self.name,
			self.member,
			write=1,
			share=1,
			flags={"ignore_share_permission": True},
		)


def has_website_permission(doc, ptype, user, verbose=False):
	# A revoked certificate is still readable by anyone it was published to, but
	# it can no longer be printed or served as a file.
	if doc.status == "Revoked" and ptype != "read":
		return False
	if ptype in ["read", "print"] and doc.published:
		return True
	if doc.member == user and ptype == "create":
		return True
	return False


def get_certificate_identity_key(
	member: str = None,
	course: str = None,
	batch_name: str = None,
	certificate_type: str = None,
	chapter: str = None,
	lesson: str = None,
) -> str:
	"""Stable natural key for one student's certificate of one entity.

	`|` is used as the separator because it cannot appear in a User email, a
	DocType name or a Select option value, so two different tuples can never
	collide by concatenation. The result is the column the unique index is built
	on, which is what makes issuance idempotent under retries and races.

	The longest possible key is bounded: course and batch names are hashes, a
	chapter name is `"{####} {title}"`, a lesson name is a hash and a member is an
	email, so the result fits the 512-character column the index is built on.
	"""
	return "|".join(
		[certificate_type or "Course", member or "", course or "", batch_name or "", chapter or "", lesson or ""]
	)


def get_certificate_by_public_id(certificate_id: str):
	"""Resolve a public certificate ID to the certificate's internal name.

	Returns the internal `name`, never the caller's input, because every caller
	goes on to load the document by name. The legacy fallback keeps every URL that
	was handed out before this feature working, so introducing public IDs never
	breaks links already in student inboxes.
	"""
	if not certificate_id:
		return None
	name = frappe.db.get_value(
		"LMS Certificate", {"certificate_id": certificate_id}, "name"
	)
	if name:
		return name
	if frappe.db.exists("LMS Certificate", certificate_id):
		return certificate_id
	return None


def is_certified(course):
	"""The Course-level certificate for the session user, if it is still valid.

	Scoped to the Course type and to valid certificates: with four certificate
	levels in play, a Lesson certificate must not make the course look certified,
	and a revoked certificate must not either.
	"""
	certificate = frappe.db.get_value(
		"LMS Certificate",
		{
			"member": frappe.session.user,
			"course": course,
			"certificate_type": "Course",
			"status": "Valid",
		},
		"name",
	)
	return certificate


@frappe.whitelist()
def create_certificate(course: str):
	certificate = is_certified(course)
	if certificate:
		return frappe.db.get_value(
			"LMS Certificate", certificate, ["name", "course", "template"], as_dict=True
		)

	else:
		validate_certification_eligibility(course)
		default_certificate_template = get_default_certificate_template()
		certificate = frappe.get_doc(
			{
				"doctype": "LMS Certificate",
				"member": frappe.session.user,
				"course": course,
				"issue_date": nowdate(),
				"template": default_certificate_template,
			}
		)
		certificate.save(ignore_permissions=True)
		return certificate


def get_default_certificate_template():
	default_certificate_template = frappe.db.get_value(
		"Property Setter",
		{
			"doc_type": "LMS Certificate",
			"property": "default_print_format",
		},
		"value",
	)
	if not default_certificate_template:
		default_certificate_template = frappe.db.get_value(
			"Print Format",
			{
				"doc_type": "LMS Certificate",
			},
		)

	return default_certificate_template


def validate_certification_eligibility(course):
	if not frappe.db.exists("LMS Enrollment", {"course": course, "member": frappe.session.user}):
		frappe.throw(_("You are not enrolled in this course."))

	if not has_full_course_access(course):
		frappe.throw(
			_("Please complete the upgrade payment for this Featured course to get certified."),
			frappe.PermissionError,
		)

	if not frappe.db.get_value("LMS Course", course, "enable_certification"):
		frappe.throw(_("Certification is not enabled for this course."))

	progress = frappe.db.get_value(
		"LMS Enrollment", {"course": course, "member": frappe.session.user}, "progress"
	)
	if progress < 100:
		frappe.throw(_("You have not completed the course yet."))


def has_permission(doc, ptype="read", user=None):
	user = user or frappe.session.user
	roles = frappe.get_roles(user)
	if PRIVILEGED_ROLES & set(roles):
		return True

	# Revocation must hide the PDF, not the history, so it is enforced here rather
	# than in the certificate API: every route that can serve the document goes
	# through this hook.
	#
	# `read` has to be refused too, and that is the load-bearing part. Frappe
	# serves an attachment only when the document it hangs off is readable -
	# `File.is_downloadable()` defers to the parent document's `read` permission -
	# so leaving `read` open left `/private/files/<name>.pdf` serving a revoked
	# certificate to anyone who kept the URL, no matter what the API answered.
	# `print` and `email` are refused for the same reason.
	#
	# The history is unaffected: the record is never deleted, and the student's
	# certificate centre, the admin screen and public verification all read
	# revoked rows without consulting this hook (`get_all`/`get_value`).
	if doc.status == "Revoked":
		return ptype == "select"

	if doc.owner == user:
		return True
	# A student always sees their own certificate record. A revoked one is dealt
	# with above, so this only covers certificates that are still valid.
	if doc.member == user and ptype in ("read", "select", "print"):
		return True
	if ptype not in ("read", "select", "print"):
		return False
	return doc.published


def get_permission_query_conditions(user):
	user = user or frappe.session.user
	roles = frappe.get_roles(user)
	if PRIVILEGED_ROLES & set(roles):
		return None
	# Scope the list to the student's own certificates plus publicly published
	# ones. Relying on `published` alone would hide a student's own certificate
	# from their own certificate centre.
	return f"""(`tabLMS Certificate`.member = {frappe.db.escape(user)}
		or `tabLMS Certificate`.published = 1)"""

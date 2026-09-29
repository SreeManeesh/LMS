"""Backfill the automatic-certificate columns and build the identity index.

Runs in `[post_model_sync]` because the new columns must already exist. The unique
index on `identity_key` is created here rather than with `"unique": 1` in the
DocType JSON, because model sync builds indexes immediately and the existing rows
have to be checked for collisions first.
"""

import frappe
from frappe import _
from frappe.model.naming import make_autoname
from frappe.utils import nowdate

from lms.lms.doctype.lms_certificate.lms_certificate import get_certificate_identity_key

INDEX_NAME = "uk_lms_certificate_identity"


def execute():
	# Legacy rows predate these fields; a blank certificate type means Course,
	# which is the only type that existed before this feature.
	frappe.db.sql(
		"update `tabLMS Certificate` set certificate_type = 'Course'"
		" where ifnull(certificate_type, '') = ''"
	)
	frappe.db.sql(
		"update `tabLMS Certificate` set status = 'Valid' where ifnull(status, '') = ''"
	)
	frappe.db.sql(
		"update `tabLMS Certificate` set regeneration_count = 0"
		" where ifnull(regeneration_count, 0) = 0"
	)

	assign_public_certificate_ids()
	backfill_identity_keys()
	create_identity_index()


def assign_public_certificate_ids():
	"""Give every pre-existing certificate a public ID.

	The unique index on `certificate_id` is already in place by this point, and
	unset values are NULL (which a unique index tolerates), so the backfill only
	has to produce distinct numbers.
	"""
	rows = frappe.db.sql(
		"select name from `tabLMS Certificate` where ifnull(certificate_id, '') = ''",
		as_dict=True,
	)
	for row in rows:
		frappe.db.set_value(
			"LMS Certificate",
			row.name,
			"certificate_id",
			make_autoname("CERT-.YYYY.-.######", doctype="LMS Certificate"),
			update_modified=False,
		)


def backfill_identity_keys():
	"""Populate `identity_key`, revoking rather than deleting any collision.

	Two legacy rows can only collide if the old coarse duplicate check was
	bypassed (for example by `ignore_permissions`). Revoking the later row keeps
	the issuance history intact, which is what the revocation rules require, and
	frees the value for the unique index.
	"""
	rows = frappe.db.sql(
		"""select name, member, course, batch_name, certificate_type, chapter, lesson
		   from `tabLMS Certificate` order by creation asc""",
		as_dict=True,
	)
	seen = set()
	for row in rows:
		identity_key = get_certificate_identity_key(
			member=row.member,
			course=row.course,
			batch_name=row.batch_name,
			certificate_type=row.certificate_type,
			chapter=row.chapter,
			lesson=row.lesson,
		)
		if identity_key in seen:
			frappe.db.set_value(
				"LMS Certificate",
				row.name,
				{
					"identity_key": None,
					"status": "Revoked",
					"revoked_on": nowdate(),
					"revoked_by": "Administrator",
					"revocation_reason": _(
						"Duplicate of an earlier certificate for the same member and entity."
					),
				},
				update_modified=False,
			)
			continue
		seen.add(identity_key)
		frappe.db.set_value(
			"LMS Certificate", row.name, "identity_key", identity_key, update_modified=False
		)


def create_identity_index():
	"""The database-level guarantee that issuance is idempotent."""
	exists = frappe.db.sql(
		"""select 1 from information_schema.statistics
		   where table_schema = database() and table_name = 'tabLMS Certificate'
		     and index_name = %s""",
		(INDEX_NAME,),
	)
	if exists:
		return
	# DDL implicitly commits in MariaDB, and Frappe refuses to run such a
	# statement while the transaction has pending writes. Committing the
	# backfill first is what Frappe's own `add_index` does; the backfill is
	# already complete and idempotent, so ending the transaction here is safe.
	frappe.db.commit()
	frappe.db.sql(
		f"alter table `tabLMS Certificate` add unique index `{INDEX_NAME}` (`identity_key`)"
	)

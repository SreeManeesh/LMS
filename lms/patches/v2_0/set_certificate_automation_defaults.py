import frappe


def execute():
	"""Backfill automatic-certificate toggles on existing LMS Settings singletons.

	The four `enable_*_certificates` checks were added to the `LMS Settings`
	Single with docfield defaults (Course on, the other three off), but Frappe
	applies docfield defaults only when a doc is first created. A site whose
	`LMS Settings` singleton already existed never stored these fields, so the
	in-app Settings screen rendered every level as "off" — including Course,
	whose declared default is on.

	Guard on row existence in `tabSingles` (i.e. the field was never stored), not
	on the value: an unset Check coerces to 0, so a value-based `is None` check
	would also match a level an admin had deliberately switched off. Row-existence
	guarding keeps the patch idempotent and never overwrites a saved choice.

	The three `certificate_*` asset fields have no defaults, so there is nothing
	to backfill for them.
	"""
	defaults = {
		"enable_course_certificates": 1,
		"enable_chapter_certificates": 0,
		"enable_lesson_certificates": 0,
		"enable_unit_certificates": 0,
	}
	stored = {
		d.field
		for d in frappe.db.sql(
			"""select field from tabSingles
			   where doctype = 'LMS Settings' and field in %(fields)s""",
			{"fields": tuple(defaults)},
			as_dict=True,
		)
	}
	for field, value in defaults.items():
		if field not in stored:
			frappe.db.set_single_value("LMS Settings", field, value)

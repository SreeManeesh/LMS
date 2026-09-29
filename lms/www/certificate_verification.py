"""Public certificate verification entry point.

`/verify/certificate/<certificate_id>` resolves here and hands the public ID to
the SPA's verification screen, which calls the guest-readable
`verify_certificate` API. Mirrors the existing `certificate` www page, which also
redirects rather than rendering its own HTML.
"""

import frappe

from lms.hooks import get_lms_path


def get_context(context):
	context.no_cache = 1
	certificate_id = frappe.form_dict.certificate_id
	frappe.local.flags.redirect_location = (
		f"/{get_lms_path()}/verify/certificate/{certificate_id}"
	)
	raise frappe.Redirect

from urllib.parse import quote

import frappe

from lms.lms.doctype.lms_certificate.lms_certificate import get_certificate_by_public_id


def get_context(context):
	context.no_cache = 1
	requested_id = frappe.form_dict.certificate_id
	# Accepts the public certificate ID as well as the legacy internal name, so
	# links issued before public IDs existed keep working.
	certificate_id = get_certificate_by_public_id(requested_id) or requested_id
	template = frappe.db.get_value("LMS Certificate", certificate_id, "template")
	template = quote(template)

	frappe.local.flags.redirect_location = f"/api/method/frappe.utils.print_format.download_pdf?doctype=LMS+Certificate&name={certificate_id}&format={template}"
	raise frappe.Redirect

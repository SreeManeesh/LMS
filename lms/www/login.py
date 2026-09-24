import frappe
from frappe import _
from urllib.parse import urlparse

from lms.lms.utils import get_lms_route

no_cache = True


def get_context(context):
	redirect_to = sanitize_redirect(frappe.local.request.args.get("redirect-to"))

	# Already signed in: skip the login page entirely and go to the app.
	if frappe.session.user != "Guest":
		frappe.local.flags.redirect_location = redirect_to or get_lms_route()
		raise frappe.Redirect

	context.no_header = True
	context.for_test = "login.html"
	context["title"] = _("Login")
	context["hide_login"] = True
	context["app_name"] = (
		frappe.get_website_settings("app_name")
		or frappe.get_system_settings("app_name")
		or _("Learning")
	)
	context["logo"] = (
		frappe.get_website_settings("app_logo") or "/assets/lms/frontend/learning.svg"
	)
	context["favicon"] = (
		frappe.get_website_settings("favicon") or "/assets/lms/frontend/favicon.png"
	)
	context["disable_signup"] = frappe.get_website_settings("disable_signup")
	context["lms_path"] = get_lms_route()
	context["redirect_to"] = redirect_to
	context["csrf_token"] = frappe.sessions.get_csrf_token()
	context["user_category"] = frappe.db.get_single_value("LMS Settings", "user_category")
	context["custom_signup_content"] = frappe.db.get_single_value(
		"LMS Settings", "custom_signup_content"
	)
	context["allow_guest_access"] = frappe.db.get_single_value(
		"LMS Settings", "allow_guest_access"
	)

	return context


def sanitize_redirect(redirect: str | None) -> str | None:
	"""Only allow same-domain redirects."""
	if not redirect:
		return redirect

	parsed_redirect = urlparse(redirect)
	if parsed_redirect.netloc and parsed_redirect.netloc != urlparse(frappe.local.request.url).netloc:
		return None

	return parsed_redirect.geturl()

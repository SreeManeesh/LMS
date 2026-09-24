# Copyright (c) 2026, Frappe and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime


class LMSCourseUpdate(Document):
	def validate(self):
		self.validate_content()
		if not self.published_on:
			self.published_on = now_datetime()

	def validate_content(self):
		if not self.title or not self.title.strip():
			frappe.throw(_("Title is required for a course update."))
		if not self.message or not self.message.strip():
			frappe.throw(_("Message is required for a course update."))
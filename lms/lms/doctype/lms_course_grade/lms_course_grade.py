# Copyright (c) 2026, Frappe and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime


class LMSCourseGrade(Document):
	def validate(self):
		self.computed_on = now_datetime()
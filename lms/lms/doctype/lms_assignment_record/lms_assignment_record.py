# Copyright (c) 2026, Frappe and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class LMSAssignmentRecord(Document):
	def validate(self):
		if self.max_score is None or self.max_score <= 0:
			self.max_score = 100

		if self.score is None:
			self.score = 0

		if self.score < 0:
			raise frappe.ValidationError("Score cannot be negative.")

		if self.score > self.max_score:
			self.score = self.max_score

		self.percentage = round(self.score / self.max_score * 100, 2)

		if self.assignment_type:
			self.assignment_type_title = frappe.db.get_value(
				"LMS Course Assignment Type", self.assignment_type, "title"
			)
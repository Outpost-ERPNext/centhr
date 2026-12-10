# Copyright (c) 2026, Outpost Work LLP and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from centhr.payroll_dashboard.confidential import clear_rules_cache

# The batches every company has; a confidential batch needs its own name
RESERVED_BATCHES = ("Regular", "Exited")


class PayrollStructureRule(Document):
	def validate(self):
		self.company = frappe.db.get_value("Salary Structure", self.salary_structure, "company")
		if self.confidential:
			self.validate_batch()
		else:
			self.set("allowed_roles", [])
			self.batch_name = None
		if not self.auto_attendance:
			self.override_absent = 0

	def validate_batch(self):
		self.batch_name = (self.batch_name or "").strip()
		if not any(row.role for row in self.allowed_roles) or not self.batch_name:
			frappe.throw(
				_("A confidential salary structure needs at least one allowed role and a payroll batch.")
			)
		if self.batch_name in RESERVED_BATCHES:
			frappe.throw(
				_("{0} is the name of a standard batch. Give the confidential batch its own name.").format(
					self.batch_name
				)
			)

	def on_update(self):
		clear_rules_cache()

	def on_trash(self):
		clear_rules_cache()

	def after_rename(self, old, new, merge=False):
		clear_rules_cache()

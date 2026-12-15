# Copyright (c) 2026, Outpost Work LLP and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from centhr.pms.company_access import get_companies


class PMSQuestion(Document):
	def validate(self):
		# A general question is asked for everyone, so a leftover scope would only mislead
		if self.is_a_general_question:
			self.department = None
			self.designation = None
		self.set_company()

	def set_company(self):
		"""Questions without a company are shared by all of them, and only Super HR makes those. What
		a company's HR adds is for their own company."""
		if self.department:
			self.company = frappe.db.get_value("Department", self.department, "company")
		companies = get_companies()
		if companies is None or frappe.flags.centhr_migration:
			return
		if self.company:
			if self.company not in companies:
				frappe.throw(_("This question would belong to {0}, which is not your company.").format(self.company))
			return
		if len(companies) != 1:
			frappe.throw(_("Choose the company this question is for."))
		self.company = next(iter(companies))

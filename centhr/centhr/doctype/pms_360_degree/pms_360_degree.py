# Copyright (c) 2026, Outpost Work LLP and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

# What a submitted department keeps
WEIGHT_FIELDS = ("superior", "superior_weight", "peers", "peers_weight")


class PMS360Degree(Document):
	def autoname(self):
		abbr = frappe.get_cached_value("Company", self.company, "abbr")
		self.name = f"PMS 360-{abbr}-{self.fiscal_year}-{self.quarter}"

	def validate(self):
		self.validate_one_per_quarter()
		self.validate_departments()
		# A setup migrated from the CentHR site brings its submitted departments along
		if not frappe.flags.centhr_migration and not self.flags.submitting_departments:
			self.validate_submitted()

	def validate_one_per_quarter(self):
		filters = {"company": self.company, "fiscal_year": self.fiscal_year, "quarter": self.quarter}
		existing = frappe.db.get_value(self.doctype, {**filters, "name": ["!=", self.name]}, "name")
		if existing:
			frappe.throw(
				_("{0} already has a 360 review for {1} {2}: {3}").format(
					self.company, self.quarter, self.fiscal_year, existing
				),
				title=_("Already Exists"),
			)

	def validate_departments(self):
		seen = set()
		for row in self.departments:
			if row.department in seen:
				frappe.throw(_("Row {0}: {1} is listed twice.").format(row.idx, row.department))
			seen.add(row.department)
			if frappe.db.get_value("Department", row.department, "company") != self.company:
				frappe.throw(
					_("Row {0}: {1} is not a department of {2}.").format(
						row.idx, row.department, self.company
					)
				)
			self.validate_weights(row)

	def validate_submitted(self):
		"""A submitted department keeps its weights, and only Submit marks one as submitted."""
		before = self.get_doc_before_save()
		final = {row.department: row for row in before.departments if row.submitted} if before else {}
		for row in self.departments:
			saved = final.pop(row.department, None)
			row.submitted = int(bool(saved))
			if saved and any(cint(row.get(field)) != cint(saved.get(field)) for field in WEIGHT_FIELDS):
				frappe.throw(
					_("Row {0}: {1} is submitted, so its weights can no longer change. Reopen it first.").format(
						row.idx, row.department
					),
					title=_("Department Submitted"),
				)
		if final:
			frappe.throw(
				_("{0} is submitted, so it cannot be removed. Reopen it first.").format(", ".join(final)),
				title=_("Department Submitted"),
			)

	def submit_departments(self, departments: list[str] | None = None) -> int:
		"""Make the weights of these departments final, or of all of them. Their employees can then get
		a questionnaire. Returns how many were submitted now."""
		rows = [row for row in self.departments if not row.submitted and (not departments or row.department in departments)]
		for row in rows:
			row.submitted = 1
		self.save_submitted()
		return len(rows)

	def reopen_department(self, department: str) -> None:
		"""Take a submitted department back to change its weights, while nobody has a questionnaire."""
		used = frappe.db.count(
			"PMS Questionnaire",
			{"department": department, "fiscal_year": self.fiscal_year, "quarter": self.quarter},
		)
		if used:
			frappe.throw(
				_("{0} questionnaires of {1} use these weights, so it cannot be reopened.").format(used, department)
			)
		for row in self.departments:
			if row.department == department:
				row.submitted = 0
		self.save_submitted()

	def save_submitted(self) -> None:
		self.flags.submitting_departments = True
		self.save()

	def validate_weights(self, row):
		if not row.superior and not row.peers:
			frappe.throw(_("Row {0}: choose who reviews {1}.").format(row.idx, row.department))
		total = 0.0
		for enabled, weight, label in (
			(row.superior, row.superior_weight, _("Line Manager Weight")),
			(row.peers, row.peers_weight, _("Peer Weight")),
		):
			if not enabled:
				continue
			# A form sends a default the user did not touch as text
			if not 0 < flt(weight) <= 100:
				frappe.throw(_("Row {0}: {1} must be between 1 and 100.").format(row.idx, label))
			total += flt(weight)
		if total != 100:
			frappe.throw(
				_("Row {0}: the weights of {1} must add up to 100. They add up to {2}.").format(
					row.idx, row.department, flt(total, 2)
				)
			)

	def on_trash(self):
		"""The questionnaires of the quarter are asked and scored by this setup."""
		used = frappe.db.count(
			"PMS Questionnaire",
			{"company": self.company, "fiscal_year": self.fiscal_year, "quarter": self.quarter},
		)
		if used:
			frappe.throw(
				_("{0} questionnaires of {1} {2} use this setup, so it cannot be deleted.").format(
					used, self.quarter, self.fiscal_year
				)
			)


def get_department_review(company: str, department: str, fiscal_year: str, quarter: str):
	"""Who reviews a department's employees in a quarter and with what weights. None when the
	department is not part of that quarter's 360 review."""
	parent = frappe.db.get_value(
		"PMS 360 Degree", {"company": company, "fiscal_year": fiscal_year, "quarter": quarter}, "name"
	)
	if not parent:
		return None
	rows = frappe.get_all(
		"PMS 360 Degree Departments",
		filters={"parent": parent, "department": department},
		fields=["department", "superior", "superior_weight", "peers", "peers_weight"],
	)
	return rows[0] if rows else None

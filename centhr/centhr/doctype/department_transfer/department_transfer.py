# Copyright (c) 2026, Outpost Work LLP and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class DepartmentTransfer(Document):
	"""Moves an employee to another department. Submitting an Approved transfer changes the
	Employee's department; cancelling it puts the old department back."""

	def validate(self):
		employee = frappe.db.get_value("Employee", self.employee, ["department", "company"], as_dict=True)
		if not employee:
			frappe.throw(_("Employee {0} does not exist").format(self.employee))
		# A draft can sit for a while: the transfer is always from the department the employee is in now
		if self.docstatus == 0:
			self.old_department = employee.department
		if not self.company:
			self.company = employee.company
		elif self.company != employee.company:
			frappe.throw(
				_("Employee {0} belongs to {1}, not to {2}").format(self.employee, employee.company, self.company)
			)
		if self.new_department == self.old_department:
			frappe.throw(_("The employee is already in {0}").format(self.new_department))
		department_company = frappe.db.get_value("Department", self.new_department, "company")
		if department_company and department_company != self.company:
			frappe.throw(
				_("Department {0} belongs to {1}, not to {2}").format(
					self.new_department, department_company, self.company
				)
			)

	def before_submit(self):
		if self.status == "Pending":
			frappe.throw(_("Set Status to Approved or Rejected before submitting"))

	def on_submit(self):
		if self.status == "Approved":
			self.set_employee_department(self.old_department, self.new_department)

	def on_cancel(self):
		if self.status != "Approved":
			return
		current = frappe.db.get_value("Employee", self.employee, "department")
		if current != self.new_department:
			frappe.msgprint(
				_("The employee is no longer in {0}, so their department was left as {1}").format(
					self.new_department, current or _("empty")
				)
			)
			return
		self.set_employee_department(self.new_department, self.old_department)

	def set_employee_department(self, from_department, to_department):
		# A full save, so the Employee hooks run and the change syncs to the target sites
		employee = frappe.get_doc("Employee", self.employee)
		employee.department = to_department
		employee.save(ignore_permissions=True)
		employee.add_comment(
			"Info",
			_("Department changed from {0} to {1} by Department Transfer {2}").format(
				from_department or _("none"), to_department or _("none"), self.name
			),
		)

# Copyright (c) 2026, Outpost Work LLP and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.share import add_docshare

from centhr.customization.department_transfer import (
	STATE_APPROVED,
	STATE_CURRENT_HEAD,
	STATE_PENDING,
	STATE_REJECTED,
)

HEAD_FIELDS = {STATE_PENDING: "old_department_head", STATE_CURRENT_HEAD: "new_department_head"}
# What the heads approve, so it cannot change once the first of them has
APPROVED_FIELDS = (
	"company",
	"employee",
	"old_department",
	"new_department",
	"old_designation",
	"new_designation",
	"old_department_head",
	"new_department_head",
)


class DepartmentTransfer(Document):
	"""Moves an employee to another department, and optionally to another designation, once the heads of both
	departments approve it (centhr.customization.department_transfer). Submitting an Approved transfer
	changes the Employee; cancelling it puts the old values back."""

	def validate(self):
		employee = frappe.db.get_value(
			"Employee", self.employee, ["department", "designation", "company"], as_dict=True
		)
		if not employee:
			frappe.throw(_("Employee {0} does not exist").format(self.employee))
		self.set_status()
		if self.status == "Pending" and self.get("workflow_state") != STATE_CURRENT_HEAD:
			# A draft can sit for a while: the transfer is always from where the employee is now
			self.old_department = employee.department
			self.old_designation = employee.designation
			self.old_department_head = get_department_head(self.old_department)
			self.new_department_head = get_department_head(self.new_department)
		else:
			self.validate_approved_values(employee)
		if not self.company:
			self.company = employee.company
		elif self.company != employee.company:
			frappe.throw(
				_("Employee {0} belongs to {1}, not to {2}").format(self.employee, employee.company, self.company)
			)
		if self.new_department == self.old_department:
			frappe.throw(_("The employee is already in {0}").format(self.new_department))
		if self.new_designation and self.new_designation == self.old_designation:
			frappe.throw(_("The employee is already a {0}").format(self.new_designation))
		department_company = frappe.db.get_value("Department", self.new_department, "company")
		if department_company and department_company != self.company:
			frappe.throw(
				_("Department {0} belongs to {1}, not to {2}").format(
					self.new_department, department_company, self.company
				)
			)

	def set_status(self):
		# Only the workflow approves: a status sent by the client is ignored
		state = self.get("workflow_state")
		self.status = state if state in (STATE_APPROVED, STATE_REJECTED) else "Pending"

	def validate_approved_values(self, employee):
		before = self.get_doc_before_save()
		if before and any(self.get(field) != before.get(field) for field in APPROVED_FIELDS):
			frappe.throw(_("The transfer cannot be changed after a department head has approved it"))
		if self.status != "Rejected" and employee.department != self.old_department:
			frappe.throw(
				_("The employee is no longer in {0}. Reject this transfer and create a new one.").format(
					self.old_department
				)
			)

	def before_submit(self):
		if self.status == "Pending":
			frappe.throw(_("The heads of both departments must approve the transfer first"))

	def on_update(self):
		self.share_with_next_head()

	def share_with_next_head(self):
		"""Department heads may have no HR role. A share lets the head whose turn it is open and approve
		(submit) this one transfer, and notifies them."""
		if self.docstatus != 0:
			return
		head_field = HEAD_FIELDS.get(self.get("workflow_state") or STATE_PENDING)
		head = self.get(head_field)
		if not head or not (self.has_value_changed("workflow_state") or self.has_value_changed(head_field)):
			return
		add_docshare(
			self.doctype,
			self.name,
			head,
			read=1,
			write=1,
			submit=1,
			notify=int(head != frappe.session.user),
			flags={"ignore_share_permission": True},
		)

	def on_submit(self):
		if self.status != "Approved":
			return
		changes = {"department": (self.old_department, self.new_department)}
		if self.new_designation:
			changes["designation"] = (self.old_designation, self.new_designation)
		self.update_employee(changes)

	def on_cancel(self):
		if self.status != "Approved":
			return
		current = frappe.db.get_value("Employee", self.employee, ["department", "designation"], as_dict=True)
		reverts = {"department": (self.new_department, self.old_department)}
		if self.new_designation:
			reverts["designation"] = (self.new_designation, self.old_designation)

		changes = {}
		for field, (applied, previous) in reverts.items():
			# Leave a value alone if something else changed it after this transfer
			if current[field] == applied:
				changes[field] = (applied, previous)
			else:
				frappe.msgprint(
					_("The employee's {0} is no longer {1}, so it was left as {2}").format(
						_(field), applied, current[field] or _("empty")
					)
				)
		if changes:
			self.update_employee(changes)

	def update_employee(self, changes):
		"""changes maps an Employee field to (from_value, to_value)."""
		# A full save, so the Employee hooks run and the change syncs to the target sites
		employee = frappe.get_doc("Employee", self.employee)
		for field, (_from_value, to_value) in changes.items():
			employee.set(field, to_value)
		employee.save(ignore_permissions=True)
		summary = ", ".join(
			_("{0} changed from {1} to {2}").format(
				_(field.title()), from_value or _("none"), to_value or _("none")
			)
			for field, (from_value, to_value) in changes.items()
		)
		employee.add_comment("Info", _("{0} by Department Transfer {1}").format(summary, self.name))


def get_department_head(department: str | None) -> str | None:
	return frappe.db.get_value("Department", department, "head_of_department") if department else None

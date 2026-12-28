# Copyright (c) 2026, Outpost Work LLP and Contributors
# See license.txt

from unittest.mock import patch

import frappe
from erpnext.setup.doctype.employee.employee import Employee
from frappe.model.workflow import WorkflowTransitionError, apply_workflow
from frappe.tests import IntegrationTestCase

PREFIX = "_Test DT"
STATE_CURRENT_HEAD = "Approved by Current HOD"


class IntegrationTestDepartmentTransfer(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		# Employee saves must not sync to the target sites
		frappe.flags.centhr_migration = True
		cls.company = frappe.db.get_value("Company", {}, "name")
		# Plain users without an HR role: they reach the transfer only through its share
		cls.old_head = cls.make_user("old-head")
		cls.new_head = cls.make_user("new-head")
		cls.hr_manager = cls.make_user("hr", "HR Manager", "Super HR")
		cls.from_department = cls.make_department("From", cls.old_head)
		cls.to_department = cls.make_department("To", cls.new_head)

	@classmethod
	def tearDownClass(cls):
		frappe.flags.centhr_migration = False
		super().tearDownClass()

	@classmethod
	def make_user(cls, key, *roles):
		email = f"dt-{key}@example.com"
		if not frappe.db.exists("User", email):
			user = frappe.get_doc(
				{"doctype": "User", "email": email, "first_name": key, "send_welcome_email": 0}
			).insert(ignore_permissions=True)
			if roles:
				user.add_roles(*roles)
		return email

	@classmethod
	def make_department(cls, key, head):
		name = frappe.db.get_value("Department", {"department_name": f"{PREFIX} {key}", "company": cls.company})
		if name:
			return name
		return (
			frappe.get_doc(
				{
					"doctype": "Department",
					"department_name": f"{PREFIX} {key}",
					"company": cls.company,
					"head_of_department": head,
				}
			)
			.insert(ignore_permissions=True)
			.name
		)

	def setUp(self):
		frappe.set_user("Administrator")
		self.addCleanup(frappe.set_user, "Administrator")
		# The test employee has only the fields a transfer needs
		mandatory = patch.object(Employee, "_validate_mandatory")
		mandatory.start()
		self.addCleanup(mandatory.stop)
		employee = frappe.get_doc(
			{
				"doctype": "Employee",
				"first_name": f"{PREFIX} {frappe.generate_hash(length=6)}",
				"gender": "Male",
				"date_of_birth": "1990-01-01",
				"date_of_joining": "2020-01-01",
				"company": self.company,
				"department": self.from_department,
				"status": "Active",
			}
		)
		employee.flags.ignore_permissions = True
		employee.flags.ignore_mandatory = True
		employee.insert()
		self.employee = employee.name

	def make_transfer(self, new_department=None, **values):
		return frappe.get_doc(
			{
				"doctype": "Department Transfer",
				"company": self.company,
				"employee": self.employee,
				"new_department": new_department or self.to_department,
				**values,
			}
		).insert()

	def act(self, transfer, user, action="Approve"):
		with self.set_user(user):
			frappe.get_doc(transfer.doctype, transfer.name).check_permission("read")
			apply_workflow(transfer.as_dict(), action)
		transfer.reload()

	def approve(self, transfer):
		self.act(transfer, self.old_head)
		self.act(transfer, self.new_head)

	def department(self):
		return frappe.db.get_value("Employee", self.employee, "department")

	def test_both_heads_approve(self):
		transfer = self.make_transfer()
		self.assertEqual(
			(transfer.old_department, transfer.old_department_head, transfer.new_department_head),
			(self.from_department, self.old_head, self.new_head),
		)

		self.act(transfer, self.old_head)
		self.assertEqual((transfer.workflow_state, transfer.docstatus), (STATE_CURRENT_HEAD, 0))
		self.assertEqual(self.department(), self.from_department)

		self.act(transfer, self.new_head)
		self.assertEqual((transfer.status, transfer.docstatus), ("Approved", 1))
		self.assertEqual(self.department(), self.to_department)

	def test_only_the_head_whose_turn_it_is_approves(self):
		transfer = self.make_transfer()
		self.assertRaises(frappe.PermissionError, self.act, transfer, self.new_head)
		self.assertRaises(WorkflowTransitionError, self.act, transfer, self.hr_manager)

		self.act(transfer, self.old_head)
		self.assertRaises(WorkflowTransitionError, self.act, transfer, self.old_head)
		self.assertRaises(WorkflowTransitionError, self.act, transfer, self.hr_manager)

	def test_either_head_can_reject(self):
		first = self.make_transfer()
		self.act(first, self.old_head, "Reject")
		second = self.make_transfer()
		self.act(second, self.old_head)
		self.act(second, self.new_head, "Reject")

		for transfer in (first, second):
			self.assertEqual((transfer.status, transfer.docstatus), ("Rejected", 1))
		self.assertEqual(self.department(), self.from_department)

	def test_hr_manager_approves_for_departments_without_a_head(self):
		for department in (self.from_department, self.to_department):
			head = frappe.db.get_value("Department", department, "head_of_department")
			frappe.db.set_value("Department", department, "head_of_department", None)
			self.addCleanup(frappe.db.set_value, "Department", department, "head_of_department", head)

		transfer = self.make_transfer()
		self.act(transfer, self.hr_manager)
		self.act(transfer, self.hr_manager)
		self.assertEqual(self.department(), self.to_department)

	def test_cannot_be_submitted_around_the_workflow(self):
		transfer = self.make_transfer(status="Approved")
		self.assertEqual(transfer.status, "Pending")
		transfer.status = "Approved"
		self.assertRaises(frappe.ValidationError, transfer.submit)

	def test_locked_after_the_first_approval(self):
		transfer = self.make_transfer()
		self.act(transfer, self.old_head)
		transfer.new_department_head = "Administrator"
		self.assertRaises(frappe.ValidationError, transfer.save)

	def test_employee_who_left_the_department_can_only_be_rejected(self):
		transfer = self.make_transfer()
		self.act(transfer, self.old_head)
		other = self.make_department("Other", self.old_head)
		frappe.db.set_value("Employee", self.employee, "department", other)

		self.assertRaises(frappe.ValidationError, self.act, transfer, self.new_head)
		transfer.reload()
		self.act(transfer, self.new_head, "Reject")
		self.assertEqual(self.department(), other)

	def test_cancel_restores_old_department(self):
		transfer = self.make_transfer()
		self.approve(transfer)
		transfer.cancel()
		self.assertEqual(self.department(), self.from_department)

	def test_same_department_is_refused(self):
		self.assertRaises(frappe.ValidationError, self.make_transfer, new_department=self.from_department)

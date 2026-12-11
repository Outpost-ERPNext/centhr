# Copyright (c) 2026, Outpost Work LLP and Contributors
# See license.txt

import frappe
from frappe.tests import IntegrationTestCase

PREFIX = "_Test DT"


class IntegrationTestDepartmentTransfer(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		# Employee saves must not sync to the target sites
		frappe.flags.centhr_migration = True
		cls.company = frappe.db.get_value("Company", {}, "name")
		cls.from_department = cls.make_department("From")
		cls.to_department = cls.make_department("To")

	@classmethod
	def tearDownClass(cls):
		frappe.flags.centhr_migration = False
		super().tearDownClass()

	@classmethod
	def make_department(cls, key):
		name = frappe.db.get_value("Department", {"department_name": f"{PREFIX} {key}", "company": cls.company})
		if name:
			return name
		return (
			frappe.get_doc(
				{"doctype": "Department", "department_name": f"{PREFIX} {key}", "company": cls.company}
			)
			.insert(ignore_permissions=True)
			.name
		)

	def setUp(self):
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

	def make_transfer(self, status="Approved", new_department=None):
		return frappe.get_doc(
			{
				"doctype": "Department Transfer",
				"employee": self.employee,
				"new_department": new_department or self.to_department,
				"status": status,
			}
		).insert()

	def department(self):
		return frappe.db.get_value("Employee", self.employee, "department")

	def test_approved_transfer_changes_department(self):
		transfer = self.make_transfer()
		self.assertEqual(transfer.old_department, self.from_department)
		transfer.submit()
		self.assertEqual(self.department(), self.to_department)

	def test_cancel_restores_old_department(self):
		transfer = self.make_transfer()
		transfer.submit()
		transfer.cancel()
		self.assertEqual(self.department(), self.from_department)

	def test_pending_transfer_cannot_be_submitted(self):
		transfer = self.make_transfer(status="Pending")
		self.assertRaises(frappe.ValidationError, transfer.submit)

	def test_rejected_transfer_keeps_department(self):
		self.make_transfer(status="Rejected").submit()
		self.assertEqual(self.department(), self.from_department)

	def test_same_department_is_refused(self):
		self.assertRaises(frappe.ValidationError, self.make_transfer, new_department=self.from_department)

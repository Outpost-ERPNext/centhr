import frappe
from frappe.permissions import add_user_permission
from frappe.tests import IntegrationTestCase

from centhr.pms import company_access
from centhr.pms.testing import make_department, make_employee, make_user

QUESTION = "PMS Question"


class TestCompanyAccess(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.company, cls.other_company = frappe.get_all("Company", pluck="name", limit=2)
		cls.ours = make_employee(
			cls.company, "AccessOurs", make_department(cls.company, "_Test Access A"), roles=None
		)
		cls.theirs = make_employee(
			cls.other_company, "AccessTheirs", make_department(cls.other_company, "_Test Access B"), roles=None
		)

	def setUp(self):
		frappe.set_user("Administrator")

	def listed(self, user: str) -> set[str]:
		frappe.set_user(user)
		names = [self.ours.name, self.theirs.name]
		return set(frappe.get_list("Employee", filters={"name": ["in", names]}, pluck="name"))

	def test_hr_sees_the_company_of_their_employee(self):
		hr = make_employee(self.company, "AccessHr", self.ours.department, roles=["HR Manager"])

		self.assertEqual(company_access.get_companies(hr.user_id), {self.company})
		self.assertFalse(frappe.db.exists("User Permission", {"user": hr.user_id, "allow": "Employee"}))
		self.assertEqual(self.listed(hr.user_id), {self.ours.name})

	def test_hr_with_a_user_permission_sees_that_company(self):
		user = make_user("pms-access-permission", ["HR Manager"])
		add_user_permission("Company", self.other_company, user, ignore_permissions=True)

		self.assertEqual(self.listed(user), {self.theirs.name})
		self.assertFalse(frappe.has_permission("Employee", "read", doc=self.ours, user=user))

	def test_hr_without_a_company_sees_nobody(self):
		self.assertEqual(self.listed(make_user("pms-access-none", ["HR Manager"])), set())

	def test_super_hr_sees_every_company(self):
		company_access.create_super_hr_role()
		user = make_user("pms-access-super", ["HR Manager", company_access.SUPER_HR])

		self.assertEqual(self.listed(user), {self.ours.name, self.theirs.name})

	def test_only_super_hr_changes_a_shared_question(self):
		shared = frappe.get_doc(
			{"doctype": QUESTION, "question": "_Test shared?", "is_a_general_question": 1}
		).insert()
		user = make_user("pms-access-question", ["HR Manager"])
		add_user_permission("Company", self.company, user, ignore_permissions=True)
		frappe.set_user(user)

		self.assertTrue(frappe.has_permission(QUESTION, "read", doc=shared))
		# Claiming it for one's own company is a change too
		shared.company = self.company
		self.assertRaises(frappe.PermissionError, shared.save)
		own = frappe.get_doc(
			{"doctype": QUESTION, "question": "_Test own?", "is_a_general_question": 1}
		).insert()
		self.assertEqual(own.company, self.company)

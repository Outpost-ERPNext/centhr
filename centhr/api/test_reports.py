import frappe
from frappe.desk.query_report import run
from frappe.permissions import add_user_permission
from frappe.tests import IntegrationTestCase

from centhr.api.reports import export_report, run_report
from centhr.pms.testing import make_department, make_employee, make_user

LEAVES = "Employee Leave Balance"
REGISTER = "Salary Register"


class TestReports(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.company, cls.other_company = frappe.get_all("Company", pluck="name", limit=2)
		cls.employee = make_employee(
			cls.company, "ReportsOurs", make_department(cls.company, "_Test Reports"), roles=None
		)
		cls.hr = make_user("reports-hr", ["HR Manager"])
		add_user_permission("Company", cls.company, cls.hr, ignore_permissions=True)

	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")

	def filters(self, **values) -> dict:
		return {"company": self.company, "from_date": "2026-01-01", "to_date": "2026-12-31", **values}

	def test_leave_balance_has_the_rows_of_the_standard_report(self):
		filters = self.filters(employee=self.employee.name, consolidate_leave_types=0)
		frappe.set_user(self.hr)
		result = run_report(LEAVES, filters)

		self.assertEqual(len(result["rows"]), frappe.db.count("Leave Type"))
		self.assertEqual(result["rows"], run(LEAVES, filters)["result"])
		self.assertIsNone(result["total"])

	def test_the_salary_register_total_is_apart_from_the_rows(self):
		slip = frappe.db.get_value(
			"Salary Slip", {"docstatus": 1}, ["company", "start_date", "end_date"], as_dict=True
		)
		if not slip:
			self.skipTest("The site has no submitted salary slip")
		filters = {
			"company": slip.company,
			"from_date": str(slip.start_date),
			"to_date": str(slip.end_date),
			"docstatus": "Submitted",
		}
		result = run_report(REGISTER, filters)

		self.assertTrue(result["rows"])
		self.assertTrue(all(isinstance(row, dict) for row in result["rows"]))
		self.assertAlmostEqual(result["total"]["net_pay"], sum(row["net_pay"] for row in result["rows"]), 2)
		self.assertNotIn("currency", [column["fieldname"] for column in result["columns"]])

	def test_another_company_is_refused(self):
		frappe.set_user(self.hr)
		for report in (LEAVES, REGISTER):
			with self.assertRaises(frappe.PermissionError):
				run_report(report, self.filters(company=self.other_company))

	def test_only_hr_runs_the_reports(self):
		frappe.set_user(make_user("reports-employee", ["Employee"]))
		for method in (run_report, export_report):
			with self.assertRaises(frappe.PermissionError):
				method(LEAVES, self.filters())

	def test_other_reports_and_a_missing_company_are_refused(self):
		self.assertRaises(frappe.PermissionError, run_report, "Employee Birthday", self.filters())
		self.assertRaises(frappe.ValidationError, run_report, REGISTER, self.filters(company=""))

	def test_export_is_an_excel_file(self):
		frappe.set_user(self.hr)
		export_report(LEAVES, self.filters(employee=self.employee.name))

		self.assertTrue(frappe.response["filename"].endswith(".xlsx"))
		self.assertTrue(frappe.response["filecontent"])

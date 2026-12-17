# Copyright (c) 2026, Outpost Work LLP and contributors
# For license information, please see license.txt

"""Creates what docs/CENTHR_PMS_GUIDE.md needs on a test site: a company, its team and their logins.

    bench --site <site> execute centhr.pms.try_setup.run --kwargs "{'password': '<choose one>'}"

That is a dry run: it shows what it would create and rolls it back. Add 'commit': True to keep it.
'other_company' names the company of the second HR login; without it, the first other company of the
site is used. Records that exist already are kept as they are, passwords included.

For test sites only: these are logins that share one password.
"""

import frappe

from centhr.pms.company_access import SUPER_HR
from centhr.pms.try_flow import QUESTIONS, Stop, say

FISCAL_YEAR = ("2025-2026", "2025-04-01", "2026-03-31")
HR = ["Employee", "HR Manager", "HR User"]
STAFF = ["Employee", "PMS User"]
MANAGER = [*STAFF, "PMS Line Manager"]
PEOPLE, SALES = "Beta People", "Beta Sales"

# login, first name, last name, department, grade, designation, reports to (login), roles
TEAM = [
	("hr.beta", "Beta", "HR", PEOPLE, "Senior Level", "HR Manager", None, HR),
	("lm.beta", "Beta", "LM", SALES, "Medium Level", "Manager", None, MANAGER),
	("one.beta", "Beta", "One", SALES, "Junior Level", "Analyst", "lm.beta", STAFF),
	("two.beta", "Beta", "Two", SALES, "Junior Level", "Analyst", "lm.beta", STAFF),
]
OTHER_HR = ("hr.outpost", "Outpost", "HR", "Human Resources", "Senior Level", "HR Manager", None, HR)

SETTINGS = {
	"overall_kpi_weight": 70,
	"overall__360_weight": 30,
	"kpi_score": [
		{"score": "0-59", "remark": "Needs Improvement"},
		{"score": "60-74", "remark": "Average"},
		{"score": "75-89", "remark": "Good"},
		{"score": "90-100", "remark": "Excellent"},
	],
	"overall_score": [
		{"score": "0-39", "remark": "Poor"},
		{"score": "40-69", "remark": "Average"},
		{"score": "70-89", "remark": "Good"},
		{"score": "90-100", "remark": "Excellent"},
	],
	"increments": [
		{"score": "0-39", "status": "Fire"},
		{"score": "40-69", "status": "PIP"},
		{"score": "70-100", "status": "Increment", "increment_": "10"},
	],
}


def run(
	password: str | None = None,
	commit: bool = False,
	other_company: str | None = None,
	company: str = "Beta Test Co",
	abbr: str = "BTC",
	domain: str = "pms.test",
) -> None:
	"""Without `commit` everything is rolled back."""
	frappe.set_user("Administrator")
	try:
		if not password:
			raise Stop("give a 'password' for the test logins.")
		TrySetup(password, company, abbr, domain, other_company).run()
	except Stop as e:
		frappe.db.rollback()
		say(f"\nStopped: {e}")
		return
	except Exception:
		# bench execute runs a method again when it raises, so the error is shown here instead
		frappe.db.rollback()
		say("\nFailed:\n" + frappe.get_traceback())
		return
	if commit:
		frappe.db.commit()
		say("\nSaved.")
	else:
		frappe.db.rollback()
		say("\nDry run: nothing was saved. Run again with commit set to keep it.")


class TrySetup:
	def __init__(self, password: str, company: str, abbr: str, domain: str, other_company: str | None):
		self.password = password
		self.company = company
		self.abbr = abbr
		self.domain = domain
		self.other_company = other_company or frappe.db.get_value("Company", {"name": ["!=", company]})

	def run(self):
		self.add_masters()
		self.add_company()
		for member in TEAM:
			self.add_employee(self.company, *member)
		self.add_other_hr()
		self.add_user("superhr", "Test", "SuperHR", [SUPER_HR, "HR Manager", "HR User", *MANAGER[1:]])
		self.map_peers()

	def add_masters(self):
		year, start, end = FISCAL_YEAR
		self.add("Fiscal Year", {"year": year}, year_start_date=start, year_end_date=end)
		self.add("KPI UOM", {"name1": "Count"})
		self.add("Employment Type", {"employee_type_name": "Full-time"})
		for *_names, grade, designation, _reports_to, _roles in TEAM:
			# A grade is named by hand: it has no field for its name
			if not frappe.db.exists("Employee Grade", grade):
				frappe.get_doc({"doctype": "Employee Grade", "__newname": grade}).insert()
				say(f"Employee Grade {grade} created")
			self.add("Designation", {"designation_name": designation})
		for question, _trait in QUESTIONS:
			self.add("PMS Question", {"question": question}, question_head="Non KPI", is_a_general_question=1)

	def add_company(self):
		self.add("Company", {"company_name": self.company}, abbr=self.abbr, default_currency="INR", country="India")
		self.add("PMS Settings", {"company": self.company}, **SETTINGS)

	def add_other_hr(self):
		if not self.other_company:
			say("No second company on this site: hr.outpost is not created. Create a company and run again.")
			return
		self.add_employee(self.other_company, *OTHER_HR)

	def map_peers(self):
		from centhr.pms.peers import PeerMapping

		PeerMapping(self.company).run()
		say(f"Peer mapping of {self.company} done")

	def add_employee(self, company, login, first, last, department, grade, designation, reports_to, roles):
		email = self.add_user(login, first, last, roles)
		if frappe.db.exists("Employee", {"user_id": email}):
			return
		employee = frappe.get_doc(
			{
				"doctype": "Employee",
				"first_name": first,
				"last_name": last,
				"gender": "Female",
				"date_of_birth": "1991-03-03",
				"date_of_joining": "2025-01-01",
				"marital_status": "Single",
				"employment_type": "Full-time",
				"status": "Active",
				"company": company,
				"department": self.add("Department", {"department_name": department, "company": company}),
				"grade": grade,
				"designation": designation,
				"user_id": email,
				"company_email": email,
				"reports_to": frappe.db.get_value("Employee", {"user_id": self.email(reports_to)}),
				"custom_no_line_manager": 0 if reports_to else 1,
				"cost_center": frappe.db.get_value("Company", company, "cost_center"),
			}
		)
		# PMS does not use the payroll fields CentHR asks for, such as the salary structure and shift
		employee.flags.ignore_mandatory = True
		employee.insert()
		say(f"Employee {employee.employee_name} ({employee.name}) created in {company}")

	def add_user(self, login: str, first: str, last: str, roles: list[str]) -> str:
		email = self.email(login)
		values = {"first_name": first, "last_name": last, "send_welcome_email": 0, "new_password": self.password}
		self.add("User", {"email": email}, **values, roles=[{"role": role} for role in roles])
		return email

	def email(self, login: str | None) -> str:
		return f"{login}@{self.domain}"

	def add(self, doctype: str, key: dict, **values) -> str:
		"""The record with this key, created when there is none."""
		name = frappe.db.get_value(doctype, key)
		if name:
			say(f"{doctype} {name} exists, kept")
			return name
		doc = frappe.get_doc({"doctype": doctype, **key, **values}).insert()
		say(f"{doctype} {doc.name} created")
		return doc.name

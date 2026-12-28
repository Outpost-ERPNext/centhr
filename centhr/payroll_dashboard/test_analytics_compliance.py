"""Analytics, reports and compliance of the Payroll Dashboard: the executive salary breakdown, the
Salary Register vs GL reco and its desk report, and statutory obligations with several accounts,
working-day deadlines and employee schedules."""

from datetime import date
from io import BytesIO
from unittest.mock import patch

import frappe
from frappe.utils import getdate

from centhr.api.payroll_run import PayrollGenerator, PayrollRun
from centhr.centhr.report.salary_register_vs_gl import salary_register_vs_gl
from centhr.payroll_dashboard import analytics, compliance, gl_reco, reports, untracked_obligations
from centhr.payroll_dashboard.salary_breakdown import BreakdownSheet, SalaryBreakdown
from centhr.payroll_dashboard.scope import Scope, totals
from centhr.payroll_dashboard.test_payroll import (
	BASE,
	COMPONENT,
	END,
	START,
	PayrollTestCase,
	submit_accruals,
)


class TestAnalyticsAndCompliance(PayrollTestCase):
	"""One regular run of the cycle, submitted and booked, that every test reads."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.entry = PayrollGenerator(cls.company, START, END, "Regular").run()
		PayrollRun(cls.entry).run_step("submit_slips")
		submit_accruals(cls.entry)
		cls.department = frappe.db.get_value("Employee", cls.staff[0].name, "department")
		cls.expense = frappe.db.get_value(
			"Salary Component Account", {"parent": COMPONENT, "company": cls.company}, "account"
		)

	# Executive salary breakdown

	def test_breakdown_by_month_department_and_employee(self):
		result = SalaryBreakdown(START, END, self.company).run()
		self.assertEqual([m["key"] for m in result["months"]], ["2031-03"])
		self.assertEqual(result["grand_totals"]["headcount"], 3)
		self.assertEqual(result["grand_totals"]["gross_pay"], 3 * BASE)
		# Without an annual CTC, the assignment's monthly base is the CTC
		self.assertEqual(result["grand_totals"]["months"]["2031-03"]["ctc"], 3 * BASE)
		group = next(g for g in result["department_groups"] if g["department"] == self.department)
		self.assertEqual((group["employee_count"], group["net_pay"]), (3, 3 * BASE))

		# An annual CTC on the assignment is spread over twelve months
		frappe.db.set_value(
			"Salary Structure Assignment", {"employee": self.staff[0].name, "docstatus": 1}, "ctc", 24000
		)
		result = SalaryBreakdown(START, END, self.company, employee=self.staff[0].name).run()
		self.assertEqual(result["grand_totals"]["headcount"], 1)
		self.assertEqual(result["grand_totals"]["ctc"], 2000)

		# A parent department takes in the departments under it
		parent = frappe.db.get_value("Department", self.department, "parent_department")
		self.assertEqual(
			SalaryBreakdown(START, END, self.company, department=parent).run()["grand_totals"]["headcount"], 3
		)

		# A range of two months has a column for each; the slips fall in the month they end in
		result = SalaryBreakdown("2031-02-01", END, self.company).run()
		self.assertEqual([m["key"] for m in result["months"]], ["2031-02", "2031-03"])
		self.assertEqual(result["grand_totals"]["months"]["2031-02"]["gross_pay"], 0)

	def test_breakdown_exports_as_a_salary_register(self):
		from openpyxl import load_workbook

		breakdown = SalaryBreakdown(START, END, self.company)
		content = BreakdownSheet(breakdown, breakdown.run(), "dept_employee").build()
		sheet = load_workbook(BytesIO(content)).active
		self.assertEqual(sheet["A1"].value, "Executive Salary Breakdown")
		self.assertIn("A4:A5", {str(r) for r in sheet.merged_cells.ranges})
		self.assertEqual(sheet["C5"].value, "CTC")
		# A department row, its three employees, then the grand total
		self.assertEqual(sheet["A6"].value, self.department)
		self.assertEqual(sheet["A10"].value, "Grand Total")
		self.assertEqual(sheet["D10"].value, 3 * BASE)

	# Analytics views

	def test_analytics_views_have_totals_and_compare_any_number_of_cycles(self):
		scope = Scope.make(START, END, self.company)
		for view in ("department", "component", "employee"):
			self.assertEqual(analytics.get_analytics(scope, view)["totals"]["gross_pay"], 3 * BASE, view)
		self.assertEqual(len(analytics.get_analytics(scope, "months", 3)["rows"]), 3)
		self.assertEqual(
			len(analytics.get_analytics(scope, "months", 99)["rows"]), analytics.MAX_MONTHS_COMPARED
		)

	def test_reco_views_filter_and_open_as_a_desk_report(self):
		result = gl_reco.reconcile(Scope.make(START, END, self.company))
		self.assertEqual(len(gl_reco.view_rows(result, "employee", "Matched")), 3)
		self.assertEqual(len(gl_reco.view_rows(result, "employee", search=self.staff[0].employee_name)), 1)
		self.assertEqual(gl_reco.view_rows(result, "employee", "Missing JV"), [])
		# The journal books earnings in one line; as it books all of them, it books each employee's
		self.assertEqual({row["journal_earnings"] for row in result["rows"]}, {BASE})
		summary = result["summary"]
		self.assertEqual((summary["employees"], summary["register_earnings"]), (3, 3 * BASE))
		self.assertEqual((summary["gl_earnings"], summary["earnings_variance"]), (3 * BASE, 0))

		columns, rows, _message, _chart, summary = salary_register_vs_gl.execute(
			{
				"company": self.company,
				"from_date": START,
				"to_date": END,
				"view": "employee",
				"department": self.department,
			}
		)
		self.assertEqual(len(rows), 3)
		self.assertIn("journal_status", [c["fieldname"] for c in columns])
		self.assertEqual(summary[0]["value"], "1 / 1")
		self.assertIn("Salary Register vs GL", [r["name"] for r in reports.get_reports()])

	def test_reco_shows_drafts_and_unbooked_slips_as_missing_jv(self):
		slip = frappe.db.get_value("Salary Slip", {"employee": self.staff[0].name, "payroll_entry": self.entry})
		frappe.db.set_value("Salary Slip", slip, "docstatus", 0)
		result = gl_reco.reconcile(Scope.make(START, END, self.company))
		row = next(r for r in result["rows"] if r["name"] == slip)
		self.assertEqual(
			(row["journal_status"], row["journal_earnings"], row["earnings_variance"]), ("Missing JV", 0, BASE)
		)
		self.assertEqual((result["summary"]["missing"], result["summary"]["unbooked"]), (1, 0))
		# The journal now books more than its slips, and does not say for whom
		others = {r["journal_status"] for r in result["rows"] if r["name"] != slip}
		self.assertEqual(others, {"JV variance"})

	def test_slip_without_a_link_finds_the_accrual_of_its_payroll_entry(self):
		frappe.db.set_value("Salary Slip", {"payroll_entry": self.entry}, "journal_entry", None)
		result = gl_reco.reconcile(Scope.make(START, END, self.company))
		self.assertEqual({r["journal_status"] for r in result["rows"]}, {"Matched"})

	def test_slip_counts_only_in_the_cycle_it_ends_in(self):
		"""The company's calendar-month slips seen in a 20th-to-19th cycle."""
		ending = Scope.make("2031-03-20", "2031-04-19", self.company)
		self.assertEqual(totals(ending.get_slips())["headcount"], 3)
		# March also overlaps the cycle before, and counted there as well
		self.assertEqual(ending.previous().get_slips(), [])

	def test_totals_count_an_employee_once(self):
		slips = Scope.make(START, END, self.company).get_slips()
		result = totals([*slips, slips[0]])
		self.assertEqual((result["headcount"], result["slips"], result["gross_pay"]), (3, 4, 4 * BASE))

	def test_statutory_component_without_an_obligation_is_suggested_and_set_up(self):
		scope = Scope.make(START, END, self.company)
		account = self.make_account("_Test Untracked Pension")
		frappe.get_doc(
			{
				"doctype": "Salary Component",
				"salary_component": "_Test Pension Employee",
				"salary_component_abbr": "_TPE",
				"type": "Deduction",
				"accounts": [{"company": self.company, "account": account}],
			}
		).insert()
		row = next(r for r in untracked_obligations.get_untracked(scope) if r["account"] == account)
		self.assertEqual(row["suggestion"]["due_day"], 7)
		# Listed, and explained per employee, before it is set up
		listed = next(o for o in compliance.get_compliance(scope)["obligations"] if o["name"] == account)
		self.assertFalse(listed["saved"])
		self.assertEqual(compliance.ObligationBreakdown(account, scope).run()["payable"], listed["payable"])
		self.assertEqual(len(untracked_obligations.set_up(scope, [account])), 1)
		self.assertNotIn(account, [r["account"] for r in untracked_obligations.get_untracked(scope)])
		tracked = [a for o in compliance.get_compliance(scope)["obligations"] for a in o["accounts"]]
		self.assertIn(account, tracked)

	def test_reports_have_an_untranslated_category_key(self):
		report = next(r for r in reports.get_reports() if r["name"] == "Salary Register vs GL")
		self.assertEqual(report["category_key"], "Payroll")

	# Statutory obligations

	def make_account(self, name: str) -> str:
		parent = frappe.db.get_value(
			"Account",
			{"company": self.company, "root_type": "Liability", "is_group": 1, "account_type": ""},
			"name",
		) or frappe.db.get_value(
			"Account", {"company": self.company, "root_type": "Liability", "is_group": 1}, "name"
		)
		return (
			frappe.get_doc(
				{
					"doctype": "Account",
					"account_name": name,
					"company": self.company,
					"parent_account": parent,
				}
			)
			.insert()
			.name
		)

	def make_journal(self, posting_date: str, lines: list[dict], reference: str | None = None) -> str:
		cost_center = frappe.get_cached_value("Company", self.company, "cost_center")
		for line in lines:
			line.setdefault("cost_center", cost_center)
			if reference:
				line.update(reference_type="Payroll Entry", reference_name=reference)
		entry = frappe.get_doc(
			{
				"doctype": "Journal Entry",
				"company": self.company,
				"posting_date": posting_date,
				"accounts": lines,
			}
		).insert()
		entry.submit()
		return entry.name

	def test_obligation_with_two_accounts_and_payroll_accruals_posted_later(self):
		employee_share, employer_share = (
			self.make_account("_Test CentHR Pension EE"),
			self.make_account("_Test CentHR Pension ER"),
		)
		obligation = frappe.get_doc(
			{
				"doctype": "Statutory Obligation",
				"obligation_name": "_Test CentHR Pension",
				"company": self.company,
				"accounts": [{"account": employee_share}, {"account": employer_share}],
				"frequency": "Monthly",
				"due_rule": "Working days after cycle end",
				"working_days": 7,
			}
		).insert()
		self.assertEqual(obligation.liability_account, employee_share)

		# The run's accrual, posted after the cycle on payout day: it counts in March, and its own debit
		# lowers what it accrued rather than counting as a remittance
		self.make_journal(
			"2031-04-03",
			[
				{"account": self.expense, "debit_in_account_currency": 450},
				{"account": employee_share, "credit_in_account_currency": 300},
				{"account": employer_share, "credit_in_account_currency": 200},
				{"account": employer_share, "debit_in_account_currency": 50},
			],
			reference=self.entry,
		)
		# A manual accrual and a remittance in the cycle
		self.make_journal(
			"2031-03-20",
			[
				{"account": self.expense, "debit_in_account_currency": 40},
				{"account": employer_share, "credit_in_account_currency": 40},
			],
		)
		self.make_journal(
			"2031-03-25",
			[
				{"account": employee_share, "debit_in_account_currency": 100},
				{"account": self.bank, "credit_in_account_currency": 100},
			],
		)

		summary = compliance.get_compliance(Scope.make(START, END, self.company))["obligations"]
		summary = next(o for o in summary if o["name"] == obligation.name)
		self.assertEqual(summary["accounts"], [employee_share, employer_share])
		self.assertEqual((summary["payable"], summary["remitted"], summary["balance"]), (490, 100, 390))
		balances = {row["account"]: row["balance"] for row in summary["account_balances"]}
		self.assertEqual(balances, {employee_share: 200, employer_share: 190})
		self.assertEqual(len([v for v in summary["accruals"] if v["payroll"]]), 1)
		# Seven working days after the cycle ends, by the company's holiday list
		self.assertEqual(
			getdate(summary["deadline"]), compliance.add_working_days(getdate(END), 7, self.company)
		)

		# The payment is split over the accounts, up to what each holds in the period
		request = compliance.request_payment(obligation.name, 390, self.bank, period=Scope.make(START, END))
		frappe.get_doc("Payment Request Form", request).approve()
		journal = compliance.make_payment_entry(frappe.get_doc("Payment Request Form", request))
		debits = {
			row.account: row.debit_in_account_currency
			for row in frappe.get_doc("Journal Entry", journal).accounts
			if row.debit_in_account_currency
		}
		self.assertEqual(debits, {employee_share: 200, employer_share: 190})

	def test_obligation_saved_with_one_account_keeps_it_as_its_first(self):
		account = self.make_account("_Test CentHR Levy Payable")
		obligation = frappe.get_doc(
			{
				"doctype": "Statutory Obligation",
				"obligation_name": "_Test CentHR Levy",
				"company": self.company,
				"liability_account": account,
				"frequency": "No deadline",
			}
		).insert()
		self.assertEqual(obligation.account_list(), [account])
		self.assertIsNone(compliance.next_deadline(frappe._dict(obligation.as_dict()), getdate(END)))
		self.assertEqual(compliance.deadline_status(100, None), "On Track")
		self.assertEqual(compliance.deadline_status(0, None), "Settled")

	def test_working_days_skip_weekends_and_holidays(self):
		monday = date(2031, 3, 31)
		self.assertEqual(compliance.add_working_days(monday, 7), date(2031, 4, 9))
		holidays = frappe.get_doc(
			"Holiday List", frappe.get_cached_value("Company", self.company, "default_holiday_list")
		)
		# The company's list has no days off, so its weekends are working days, until a holiday is added
		self.assertEqual(compliance.add_working_days(monday, 7, self.company), date(2031, 4, 7))
		holidays.append("holidays", {"holiday_date": "2031-04-02", "description": "Test"})
		holidays.save()
		self.assertEqual(compliance.add_working_days(monday, 7, self.company), date(2031, 4, 8))

	def test_allocation_stays_within_each_accounts_balance(self):
		self.assertEqual(compliance.allocate(100, ["A", "B"], {"A": 60, "B": 70}), [["A", 60], ["B", 40]])
		# What no balance covers goes to the primary account
		self.assertEqual(compliance.allocate(100, ["A", "B"], {"A": 0, "B": 30}), [["A", 70], ["B", 30]])

	def test_payment_request_carries_the_employee_schedule(self):
		obligation = frappe.get_doc(
			{
				"doctype": "Statutory Obligation",
				"obligation_name": "_Test CentHR Schedule",
				"company": self.company,
				"accounts": [{"account": self.expense}],
				"frequency": "Monthly",
				"due_day": 10,
			}
		).insert()
		period = Scope.make(START, END)
		ann, ben = self.staff[0].name, self.staff[1].name
		with self.assertRaisesRegex(frappe.ValidationError, "not what the chosen employees owe"):
			compliance.request_payment(obligation.name, 50, self.bank, period=period, employees=[ann])
		with self.assertRaisesRegex(frappe.ValidationError, "did not contribute"):
			compliance.request_payment(obligation.name, BASE, self.bank, period=period, employees=["NOBODY"])

		name = compliance.request_payment(
			obligation.name,
			2 * BASE,
			self.bank,
			period=period,
			purpose=" Pension, March ",
			employees=[ann, ben],
		)
		request = frappe.get_doc("Payment Request Form", name)
		self.assertEqual(request.purpose, "Pension, March")
		self.assertEqual({row.employee: row.amount for row in request.employees}, {ann: BASE, ben: BASE})
		self.assertEqual((getdate(request.period_from), request.includes_unallocated), (getdate(START), 0))

	def test_breakdown_lists_the_vouchers_booked_without_a_slip(self):
		account = self.make_account("_Test CentHR Direct Levy")
		obligation = frappe.get_doc(
			{
				"doctype": "Statutory Obligation",
				"obligation_name": "_Test CentHR Direct",
				"company": self.company,
				"accounts": [{"account": account}],
				"frequency": "Monthly",
				"due_day": 10,
			}
		).insert()
		journal = self.make_journal(
			"2031-03-15",
			[
				{"account": self.expense, "debit_in_account_currency": 75},
				{"account": account, "credit_in_account_currency": 75},
			],
		)
		breakdown = compliance.ObligationBreakdown(obligation.name, Scope.make(START, END)).run()
		self.assertEqual(breakdown["difference"], 75)
		self.assertEqual([v["voucher_no"] for v in breakdown["direct_entries"]], [journal])

	def test_payroll_accrual_counts_in_its_own_period_only(self):
		account = self.make_account("_Test CentHR Other Period Levy")
		obligation = frappe.get_doc(
			{
				"doctype": "Statutory Obligation",
				"obligation_name": "_Test CentHR Other Period",
				"company": self.company,
				"accounts": [{"account": account}],
				"frequency": "Monthly",
				"due_day": 10,
			}
		).insert()
		# March's payroll accrual, posted in April's cycle, and a manual accrual of April
		payroll = self.make_journal(
			"2031-04-10",
			[
				{"account": self.expense, "debit_in_account_currency": 80},
				{"account": account, "credit_in_account_currency": 80},
			],
			reference=self.entry,
		)
		manual = self.make_journal(
			"2031-04-12",
			[
				{"account": self.expense, "debit_in_account_currency": 30},
				{"account": account, "credit_in_account_currency": 30},
			],
		)

		def summary(start: str, end: str) -> dict:
			rows = compliance.get_compliance(Scope.make(start, end, self.company))["obligations"]
			return next(o for o in rows if o["name"] == obligation.name)

		march = summary(START, END)
		self.assertEqual(march["payable"], 80)
		self.assertEqual([(v["voucher_no"], v["payroll"]) for v in march["accruals"]], [(payroll, True)])
		# April counts only its own accrual: March's payroll is neither a manual accrual nor a remittance
		april = summary("2031-04-01", "2031-04-30")
		self.assertEqual((april["payable"], april["remitted"]), (30, 0))
		self.assertEqual([v["voucher_no"] for v in april["accruals"]], [manual])
		breakdown = compliance.ObligationBreakdown(
			obligation.name, Scope.make("2031-04-01", "2031-04-30")
		).run()
		self.assertEqual(
			(breakdown["difference"], [v["voucher_no"] for v in breakdown["direct_entries"]]), (30, [manual])
		)

	def test_scheduled_payment_is_debited_where_the_components_book(self):
		levy = self.make_account("_Test CentHR Split Levy")
		obligation = frappe.get_doc(
			{
				"doctype": "Statutory Obligation",
				"obligation_name": "_Test CentHR Split",
				"company": self.company,
				# The component books to the second account; the first holds a manual accrual
				"accounts": [{"account": levy}, {"account": self.expense}],
				"frequency": "Monthly",
				"due_day": 10,
			}
		).insert()
		self.make_journal(
			"2031-03-10",
			[
				{"account": self.bank, "debit_in_account_currency": 500},
				{"account": levy, "credit_in_account_currency": 500},
			],
		)
		ann = self.staff[0].name
		request = compliance.request_payment(
			obligation.name, BASE, self.bank, period=Scope.make(START, END), employees=[ann]
		)
		frappe.get_doc("Payment Request Form", request).approve()
		journal = compliance.make_payment_entry(frappe.get_doc("Payment Request Form", request))
		debits = {
			row.account: row.debit_in_account_currency
			for row in frappe.get_doc("Journal Entry", journal).accounts
			if row.debit_in_account_currency
		}
		self.assertEqual(debits, {self.expense: BASE})

	def test_breakdown_explains_slips_the_user_may_not_see(self):
		obligation = frappe.get_doc(
			{
				"doctype": "Statutory Obligation",
				"obligation_name": "_Test CentHR Hidden",
				"company": self.company,
				"accounts": [{"account": self.expense}],
				"frequency": "Monthly",
				"due_day": 10,
			}
		).insert()
		period = Scope.make(START, END)
		seen = compliance.ObligationBreakdown(obligation.name, period).run()
		# As for a user who may not see the confidential employees: here, any of them
		with patch.object(Scope, "get_slips", return_value=[]):
			hidden = compliance.ObligationBreakdown(obligation.name, period).run()
		self.assertEqual((hidden["rows"], hidden["total"], hidden["not_shown"]), ([], 3 * BASE, 3 * BASE))
		self.assertEqual((seen["not_shown"], hidden["difference"]), (0, seen["difference"]))

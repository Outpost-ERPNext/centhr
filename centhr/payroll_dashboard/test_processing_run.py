"""Payroll Processing and Attendance tabs: generating batches again and per payable account, slips submitted
from the list with their accrual, missing slips, the attendance register and the exports."""

from io import BytesIO
from unittest.mock import patch

import frappe
from openpyxl import load_workbook

from centhr.api.payroll import generate_payroll_batches
from centhr.api.payroll_run import NobodyWaitingError, PartlyGeneratedError, PayrollGenerator, PayrollRun
from centhr.payroll_dashboard import attendance, master_sheet, processing, reconcile
from centhr.payroll_dashboard.scope import Scope
from centhr.payroll_dashboard.test_payroll import BASE, PayrollTestCase, make_paid_employee
from centhr.pms.testing import make_department

# Each test pays its own month, so their payroll entries do not meet
JUL = ("2031-07-01", "2031-07-31")
AUG = ("2031-08-01", "2031-08-31")
SEP = ("2031-09-01", "2031-09-30")
OCT = ("2031-10-01", "2031-10-31")
NOV = ("2031-11-01", "2031-11-30")
DEC = ("2031-12-01", "2031-12-31")
JAN = ("2031-01-01", "2031-01-31")
FEB = ("2031-02-01", "2031-02-28")
# Where the payroll entry makes its salary slips, right away for 30 employees or fewer
HRMS_ENTRY = "hrms.payroll.doctype.payroll_entry.payroll_entry"


class TestProcessingRun(PayrollTestCase):
	def slips_of(self, entry: str) -> dict[str, frappe._dict]:
		rows = frappe.get_all(
			"Salary Slip",
			filters={"payroll_entry": entry, "docstatus": ["!=", 2]},
			fields=["name", "employee", "docstatus", "net_pay", "journal_entry"],
		)
		return {row.employee: row for row in rows}

	def test_selected_slips_are_submitted_with_their_accrual(self):
		entry = PayrollGenerator(self.company, *JUL, "Regular").run()
		slips = self.slips_of(entry)
		ann, ben, cal = (slips[e.name].name for e in self.staff)

		# Two of three: booked at once, but the run still waits for the last draft
		outcome = processing.update_slips("submit", [ann, ben])
		self.assertEqual((sorted(outcome["done"]), outcome["failed"]), (sorted([ann, ben]), []))
		slips = self.slips_of(entry)
		self.assertTrue(
			all(slips[e.name].docstatus == 1 and slips[e.name].journal_entry for e in self.staff[:2])
		)
		summary = PayrollRun(entry).summary()
		self.assertEqual((summary["salary_slips_submitted"], summary["next_step"]), (0, "submit_slips"))
		self.assertEqual(summary["unbooked_slips"], 0)

		processing.update_slips("submit", [cal])
		summary = PayrollRun(entry).summary()
		self.assertEqual((summary["salary_slips_submitted"], summary["next_step"]), (1, "payment_request"))
		# Each submission booked its own slips, and nothing twice
		booked = frappe.get_all(
			"Journal Entry Account",
			filters={
				"parent": ["in", list({s.journal_entry for s in self.slips_of(entry).values()})],
				"account": self.payable,
			},
			pluck="credit_in_account_currency",
		)
		self.assertEqual(sum(booked), 3 * BASE)

	def test_slip_submitted_outside_the_entry_is_booked_first(self):
		entry = PayrollGenerator(self.company, *AUG, "Regular").run()
		ann = self.slips_of(entry)[self.staff[0].name]
		# As from Desk: submitted on its own, no accrual
		frappe.get_doc("Salary Slip", ann.name).submit()

		summary = PayrollRun(entry).summary()
		self.assertEqual((summary["unbooked_slips"], summary["next_step"]), (1, "book_accrual"))
		PayrollRun(entry).run_step("book_accrual")
		self.assertTrue(self.slips_of(entry)[self.staff[0].name].journal_entry)
		self.assertEqual(PayrollRun(entry).summary()["next_step"], "submit_slips")

	def test_missing_slips_are_created_again_and_late_joiners_paid_apart(self):
		entry = PayrollGenerator(self.company, *SEP, "Regular").run()
		frappe.delete_doc("Salary Slip", self.slips_of(entry)[self.staff[1].name].name, force=True)

		self.assertEqual(PayrollRun(entry).summary()["missing_slips"], 1)
		# Ben is still on the entry, so generating again does not pay him twice
		with self.assertRaises(NobodyWaitingError):
			PayrollGenerator(self.company, *SEP, "Regular").run()
		PayrollRun(entry).run_step("create_slips")
		self.assertEqual(set(self.slips_of(entry)), {e.name for e in self.staff})
		self.assertEqual(PayrollRun(entry).summary()["missing_slips"], 0)

		# Someone assigned a structure after the run gets a supplementary entry of their own
		late = make_paid_employee(self.company, "PayLate", self.staff[0].department, self.payable)
		# The class's data is rolled back only at its end; the other tests' runs pay only the staff
		self.addCleanup(frappe.db.set_value, "Employee", late.name, "status", "Inactive")
		supplementary = PayrollGenerator(self.company, *SEP, "Regular").generate()
		self.assertEqual(len(supplementary), 1)
		self.assertEqual(set(self.slips_of(supplementary[0])), {late.name})

	def test_each_payable_account_gets_its_own_entry(self):
		other = make_payable_account(self.company, self.payable)
		department = make_department(self.company, "_Test CentHR Payroll Two")
		apart = make_paid_employee(self.company, "PayApart", department, other)

		names = PayrollGenerator(self.company, *OCT, "Regular").generate()

		self.assertEqual(len(names), 2)
		accounts = {
			frappe.db.get_value("Payroll Entry", name, "payroll_payable_account"): name for name in names
		}
		self.assertEqual(set(accounts), {self.payable, other})
		self.assertEqual(set(self.slips_of(accounts[other])), {apart.name})
		self.assertIn(self.staff[0].name, self.slips_of(accounts[self.payable]))

		groups = processing.get_pay_groups(Scope.make(*OCT, self.company))
		self.assertTrue(groups[apart.name].startswith(other))
		self.assertNotIn(self.staff[0].name, groups)

	def test_all_batches_in_one_go(self):
		# The leaver leaves in this cycle, so the Exited batch pays them
		frappe.db.set_value("Employee", self.leaver.name, "relieving_date", "2031-11-15")
		self.addCleanup(frappe.db.set_value, "Employee", self.leaver.name, "relieving_date", "2031-03-15")

		result = generate_payroll_batches(self.company, *NOV)

		by_batch = {o["batch"]: o for o in result["outcomes"]}
		self.assertEqual(len(by_batch["Regular"]["runs"]), 1)
		self.assertEqual(set(self.slips_of(by_batch["Exited"]["runs"][0])), {self.leaver.name})
		# Run again, nobody is left; that is a skip, not an error
		again = {o["batch"]: o for o in generate_payroll_batches(self.company, *NOV)["outcomes"]}
		self.assertIn("skipped", again["Regular"])
		self.assertNotIn("error", again["Regular"])

	def test_failed_slips_say_why_instead_of_losing_the_entry(self):
		def fail(*args, **kwargs):
			frappe.throw("Set the account of the salary component")

		# Under tests HRMS keeps the entry and marks it Failed; the caller rolls it back
		frappe.db.savepoint("failed_run")
		with patch(f"{HRMS_ENTRY}.get_existing_salary_slips", side_effect=fail):
			with self.assertRaisesRegex(frappe.ValidationError, "could not be made.*Set the account"):
				PayrollGenerator(self.company, *DEC, "Regular").run()
		frappe.db.rollback(save_point="failed_run")

		def vanish(employees, args, publish_progress=True):
			"""As HRMS does outside tests: it rolls the entry back and commits only its error log."""
			frappe.log_error(
				title=f"Salary Slip creation failed for Payroll Entry {args.payroll_entry}",
				message="Traceback (most recent call last):\nfrappe.exceptions.ValidationError: No holiday list",
			)
			frappe.db.delete("Payroll Entry", {"name": args.payroll_entry})

		with patch(f"{HRMS_ENTRY}.create_salary_slips_for_employees", side_effect=vanish):
			outcome = {o["batch"]: o for o in generate_payroll_batches(self.company, *DEC)["outcomes"]}
		self.assertRegex(outcome["Regular"]["error"], r"could not be made.*No holiday list \(Error Log ")
		self.assertNotIn("runs", outcome["Regular"])

	def test_entries_made_before_a_failure_are_reported(self):
		real = PayrollGenerator.make_group_entry
		made = []

		def second_fails(generator, account, currency, department):
			if made:
				frappe.throw("No exchange rate")
			made.append(real(generator, account, currency, department))
			return made[-1]

		currency = frappe.get_cached_value("Company", self.company, "default_currency")
		department = self.staff[0].department
		groups = [(self.payable, currency, department), ("_Test Another Payable", currency, department)]
		with (
			patch.object(PayrollGenerator, "get_entry_groups", return_value=groups),
			patch.object(PayrollGenerator, "make_group_entry", second_fails),
		):
			outcome = generate_payroll_batches(self.company, *FEB)["outcomes"][0]
		self.assertEqual((outcome["batch"], outcome["runs"]), ("Regular", made))
		self.assertIn("No exchange rate", outcome["error"])
		self.assertIn(made[0], outcome["error"])
		self.assertTrue(frappe.db.exists("Payroll Entry", made[0]))

	def test_slips_with_nothing_to_book_do_not_hold_the_run_up(self):
		entry = PayrollGenerator(self.company, *JAN, "Regular").run()
		slips = [slip.name for slip in self.slips_of(entry).values()]

		def submit_unbookable(name: str):
			# As from Desk, and nothing on the slip goes into the accounts, so HRMS never books it
			frappe.get_doc("Salary Slip", name).submit()
			frappe.db.set_value(
				"Salary Detail",
				{"parent": name},
				{"do_not_include_in_total": 1, "do_not_include_in_accounts": 1},
			)

		submit_unbookable(slips[0])
		summary = PayrollRun(entry).summary()
		self.assertEqual((summary["unbooked_slips"], summary["next_step"]), (0, "submit_slips"))

		# Every slip submitted on its own: nothing is left for HRMS to submit, so they count as submitted
		for name in slips[1:]:
			submit_unbookable(name)
		PayrollRun(entry).run_step("submit_slips")
		summary = PayrollRun(entry).summary()
		self.assertEqual((summary["salary_slips_submitted"], summary["next_step"]), (1, "payment_request"))


class TestProcessingViews(PayrollTestCase):
	def test_attendance_register_codes_and_mismatch(self):
		scope = Scope.make("2031-03-01", "2031-03-31", self.company)
		ann = self.staff[0].name
		mark(ann, self.company, "2031-03-03", "Present")
		mark(ann, self.company, "2031-03-04", "Absent")
		frappe.get_doc(
			{"doctype": "Employee Checkin", "employee": ann, "time": "2031-03-04 09:00:00", "log_type": "IN"}
		).insert()

		with patch("centhr.payroll_dashboard.attendance.today", return_value="2031-03-05"):
			register = attendance.get_register(scope, employees=[ann])
			mismatch = attendance.get_checkin_mismatch(scope)

		row = register["rows"][0]
		self.assertEqual(row["days"]["2031-03-03"]["code"], "P")
		self.assertEqual(
			(row["days"]["2031-03-04"]["code"], row["days"]["2031-03-04"]["mismatch"]), ("A", True)
		)
		self.assertEqual(row["days"]["2031-03-05"]["code"], "-")
		# Days to come have no code
		self.assertNotIn("2031-03-20", row["days"])
		self.assertEqual((row["totals"]["present"], row["totals"]["absent"]), (1, 1))
		self.assertEqual(len(register["dates"]), 31)
		self.assertEqual((mismatch["employees"], mismatch["days"], mismatch["names"]), (1, 1, [ann]))

	def test_sheet_remarks_are_read_and_shown(self):
		ann = self.staff[0]
		slip = frappe._dict(
			name="SLIP-NOTE",
			employee=ann.name,
			employee_name=ann.employee_name,
			department=ann.department,
			currency="USD",
			net_pay=BASE,
			gross_pay=BASE,
			total_deduction=0,
			payment_days=31,
		)
		self.addCleanup(master_sheet.remove, self.scope)
		master_sheet.store(
			self.scope,
			"notes.csv",
			f"Employee ID,Net Pay,Notes\n{ann.name},{BASE},Bonus paid apart\n".encode(),
		)
		with patch.object(Scope, "get_slips", return_value=[slip]):
			row = reconcile.reconcile(self.scope)["rows"][0]
		self.assertEqual((row["status"], row["sheet_remarks"]), ("Matched", "Bonus paid apart"))

	def test_salary_register_has_a_column_per_component_and_totals(self):
		entry = PayrollGenerator(self.company, "2031-06-01", "2031-06-30", "Regular").run()
		names = frappe.get_all(
			"Salary Slip", filters={"payroll_entry": entry}, pluck="name", order_by="employee desc"
		)

		processing.export_salary_register(Scope.make("2031-06-01", "2031-06-30", self.company), names)
		rows = list(load_workbook(BytesIO(frappe.response.filecontent)).active.iter_rows(values_only=True))

		header = rows[3]
		self.assertIn("_Test CentHR Basic", header)
		self.assertEqual(header[-3:], ("Gross Pay", "Total Deduction", "Net Pay"))
		self.assertEqual(len(rows), 4 + len(names) + 1)
		self.assertTrue(str(rows[-1][-1]).startswith("=SUBTOTAL(9,"))
		self.assertEqual(rows[4][0], frappe.db.get_value("Salary Slip", names[0], "employee"))

	def test_slip_details_list_the_days_not_present(self):
		entry = PayrollGenerator(self.company, "2031-05-01", "2031-05-31", "Regular").run()
		ann = self.staff[0].name
		mark(ann, self.company, "2031-05-06", "Absent")
		slip = frappe.db.get_value("Salary Slip", {"payroll_entry": entry, "employee": ann})

		days = processing.get_slip_details(slip)["irregular_days"]
		self.assertEqual([(str(d.attendance_date), d.status) for d in days], [("2031-05-06", "Absent")])


def mark(employee: str, company: str, day: str, status: str) -> None:
	doc = frappe.get_doc(
		{
			"doctype": "Attendance",
			"employee": employee,
			"company": company,
			"attendance_date": day,
			"status": status,
		}
	)
	# The dates are in the future; HRMS refuses attendance ahead of today
	doc.flags.ignore_validate = True
	doc.insert()
	doc.submit()


def make_payable_account(company: str, payable: str) -> str:
	parent = frappe.db.get_value("Account", payable, "parent_account")
	return (
		frappe.get_doc(
			{
				"doctype": "Account",
				"account_name": "_Test CentHR Payroll Payable Two",
				"parent_account": parent,
				"company": company,
				"account_type": "Payable",
			}
		)
		.insert()
		.name
	)

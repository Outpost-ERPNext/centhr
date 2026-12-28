"""The Pre-Check Audit and Employees tabs: who is in the cycle, holds, check-in sync, attendance days,
reminders and salary structure changes."""

from contextlib import ExitStack, contextmanager
from unittest.mock import patch

import frappe
from frappe.utils import getdate

from centhr.api.payroll_run import PayrollGenerator, PayrollRun
from centhr.payroll_dashboard import (
	audit,
	auto_attendance,
	checkin_sync,
	mark_attendance,
	reminders,
	structures,
)
from centhr.payroll_dashboard.scope import Scope
from centhr.payroll_dashboard.test_payroll import (
	END,
	START,
	STRUCTURE,
	PayrollTestCase,
	make_paid_employee,
)
from centhr.pms.testing import make_employee

LEAVE_TYPE = "_Test CentHR Casual"
# Where AttendanceSummary and AutoAttendance read today's date
TODAY = ("centhr.payroll_dashboard.attendance.today", "centhr.payroll_dashboard.auto_attendance.today")


@contextmanager
def on(day: str):
	"""Today is `day`, for the attendance code."""
	with ExitStack() as stack:
		for target in TODAY:
			stack.enter_context(patch(target, return_value=day))
		yield


def make_leave_type() -> str:
	if not frappe.db.exists("Leave Type", LEAVE_TYPE):
		frappe.get_doc({"doctype": "Leave Type", "leave_type_name": LEAVE_TYPE}).insert()
	return LEAVE_TYPE


def open_request(doctype: str, employee: str, company: str, from_date: str, to_date: str, **values):
	"""An open leave application or a draft attendance request; only its dates matter here, and HRMS
	would refuse one this far ahead."""
	doc = frappe.new_doc(doctype).update(
		{"employee": employee, "company": company, "from_date": from_date, "to_date": to_date, **values}
	)
	doc.flags.ignore_validate = doc.flags.ignore_mandatory = True
	return doc.insert()


def checkin(employee: str, time: str):
	"""A check-in that came in without marking attendance, as an import or a device sync can bring it.
	CentHR marks attendance from a check-in when it is made, unless the check-in skips it."""
	return frappe.get_doc(
		{"doctype": "Employee Checkin", "employee": employee, "time": time, "skip_auto_attendance": 1}
	).insert()


def attendance(employee: str, company: str, day: str, status: str, **values):
	doc = frappe.get_doc(
		{
			"doctype": "Attendance",
			"employee": employee,
			"company": company,
			"attendance_date": day,
			"status": status,
			**values,
		}
	).insert()
	doc.submit()
	return doc


class TestAuditEmployees(PayrollTestCase):
	"""Each test makes its own employees, as the class's data is rolled back only at its end."""

	def audit(self):
		return audit.PayrollAudit(self.scope).run()

	def audit_row(self, employee: str):
		return next(row for row in self.audit()["rows"] if row.name == employee)

	def card(self, key: str) -> int:
		return next(card["count"] for card in self.audit()["cards"] if card["key"] == key)

	def test_cycle_leaves_out_future_joiners_and_past_leavers(self):
		future = make_employee(self.company, "AuFuture", None, roles=None).name
		frappe.db.set_value("Employee", future, "date_of_joining", "2031-04-02")
		gone = make_employee(self.company, "AuGone", None, roles=None).name
		frappe.db.set_value("Employee", gone, "relieving_date", "2031-02-27")

		rows = {row["name"]: row for row in self.scope.get_employees()}

		self.assertNotIn(future, rows)
		self.assertNotIn(gone, rows)
		# Someone who leaves in the cycle is still paid for it
		self.assertIn(self.leaver.name, rows)
		self.assertEqual(rows[self.staff[0].name]["payable_account"], self.payable)

	def test_leaver_without_structure_is_flagged(self):
		leaver = make_employee(self.company, "AuLeaverNoSSA", None, roles=None).name
		frappe.db.set_value("Employee", leaver, {"status": "Left", "relieving_date": "2031-03-20"})

		self.assertIn("structure_missing", self.audit_row(leaver).issues)

	def test_held_salary_is_left_out_of_the_check_counts(self):
		held = make_paid_employee(self.company, "AuHeld", None, self.payable).name
		frappe.db.set_value("Employee", held, {"salary_mode": "Bank", "bank_ac_no": None})
		before = self.card("bank")

		audit.set_hold(held, self.scope, "Bank details to confirm")

		# The issue still shows on the row, but does not hold payroll up
		self.assertIn("bank", self.audit_row(held).issues)
		self.assertEqual(self.card("bank"), before - 1)

	def test_pending_leave_names_each_application(self):
		employee = make_paid_employee(self.company, "AuLeave", None, self.payable).name
		application = open_request(
			"Leave Application",
			employee,
			self.company,
			"2031-03-12",
			"2031-03-14",
			leave_type=make_leave_type(),
			status="Open",
			total_leave_days=3,
		)

		row = self.audit_row(employee)

		self.assertEqual([leave.name for leave in row.pending_leaves], [application.name])
		self.assertIn(LEAVE_TYPE, row.issues["leave"])
		self.assertIn("3", row.issues["leave"])

	def test_holds_in_bulk_and_draft_slips_follow_the_hold(self):
		held, other = (make_paid_employee(self.company, f"AuHold{n}", None, self.payable).name for n in "AB")
		slip = frappe.get_doc(
			{
				"doctype": "Salary Slip",
				"employee": held,
				"start_date": START,
				"end_date": END,
				"posting_date": END,
				"payroll_frequency": "Monthly",
			}
		).insert()
		self.assertEqual(slip.status, "Draft")

		outcome = audit.set_holds([held, other], self.scope, "Exit clearance pending")
		self.assertEqual(sorted(outcome["done"]), sorted([held, other]))
		self.assertEqual(frappe.db.get_value("Salary Slip", slip.name, "status"), "Withheld")
		# Someone already on hold is skipped
		again = audit.set_holds([held], self.scope, "Twice")
		self.assertEqual((again["done"], len(again["failed"])), ([], 1))

		audit.release_hold(self.audit_row(held).hold)
		self.assertEqual(frappe.db.get_value("Salary Slip", slip.name, "status"), "Draft")

	def test_hold_after_the_entry_is_filled_is_released_by_the_entry(self):
		held = make_paid_employee(self.company, "AuHoldRun", None, self.payable).name
		# Payroll needs a department for everyone it pays, also for those the other tests made
		without = frappe.get_all(
			"Employee",
			{"company": self.company, "status": "Active", "department": ["is", "not set"]},
			pluck="name",
		)
		frappe.db.set_value("Employee", {"name": ["in", without]}, "department", self.staff[0].department)
		self.addCleanup(frappe.db.set_value, "Employee", {"name": ["in", without]}, "department", None)
		may = Scope.make("2031-05-01", "2031-05-31", self.company)
		entry = PayrollGenerator(self.company, "2031-05-01", "2031-05-31", "Regular").run()

		def withheld_on_entry():
			return frappe.db.get_value(
				"Payroll Employee Detail", {"parent": entry, "employee": held}, "is_salary_withheld"
			)

		self.assertEqual(withheld_on_entry(), 0)
		audit.set_holds([held], may, "Exit clearance pending")
		# The entry says so too, as when HRMS fills it after a hold: Desk offers to release by it
		self.assertEqual(withheld_on_entry(), 1)
		audit.release_hold(audit.PayrollAudit(may).get_holds([held])[held].name)
		self.assertEqual(withheld_on_entry(), 0)

		audit.set_holds([held], may, "Bank details to confirm")
		PayrollRun(entry).run_step("submit_slips")
		self.assertEqual(withheld_on_entry(), 1)
		self.assertTrue(PayrollRun(entry).summary()["has_withheld_salaries"])

	def test_checkins_become_attendance_with_in_and_out_time(self):
		employee = make_paid_employee(self.company, "AuCheckin", None, self.payable).name
		# Marked Absent before the check-in came in, so its check-in did not mark the day
		attendance(employee, self.company, "2031-03-04", "Absent")
		for time in ("2031-03-03 09:00:00", "2031-03-03 17:30:00", "2031-03-04 08:45:00"):
			checkin(employee, time)

		with on("2031-03-10"):
			sync = checkin_sync.CheckinSync(self.scope)
			self.assertEqual(
				sync.get_days([employee]), {employee: [getdate("2031-03-03"), getdate("2031-03-04")]}
			)
			self.assertIn("checkin", self.audit_row(employee).issues)
			outcome = sync.sync([employee])
			self.assertEqual(sync.get_days([employee]), {})

		self.assertEqual((outcome["days"], outcome["failed"]), (2, []))
		first = frappe.get_doc(
			"Attendance", {"employee": employee, "attendance_date": "2031-03-03", "docstatus": 1}
		)
		self.assertEqual(
			(first.status, str(first.in_time), str(first.out_time)),
			("Present", "2031-03-03 09:00:00", "2031-03-03 17:30:00"),
		)
		# The Absent day is amended, so the record keeps what it was
		second = frappe.get_doc(
			"Attendance", {"employee": employee, "attendance_date": "2031-03-04", "docstatus": 1}
		)
		self.assertEqual(second.status, "Present")
		self.assertTrue(second.amended_from)
		self.assertFalse(
			frappe.get_all("Employee Checkin", {"employee": employee, "attendance": ["is", "not set"]})
		)

	def test_days_say_what_they_wait_for(self):
		employee = make_paid_employee(self.company, "AuDays", None, self.payable).name
		attendance(employee, self.company, "2031-03-03", "Absent")
		checkin(employee, "2031-03-04 09:00:00")
		request = open_request("Attendance Request", employee, self.company, "2031-03-05", "2031-03-06")

		with on("2031-03-07"):
			correction = mark_attendance.AttendanceCorrection(employee, self.scope)
			kinds = {str(day["date"]): day["kind"] for day in correction.get_breakdown()}
			days = {str(day["date"]): day for day in correction.get_days()}

		self.assertEqual(
			[kinds[d] for d in ("2031-03-01", "2031-03-03", "2031-03-04", "2031-03-05")],
			["unmarked", "absent", "checkin_mismatch", "pending_request"],
		)
		self.assertEqual(
			(days["2031-03-05"]["pending"], days["2031-03-05"]["document"]), ("request", request.name)
		)
		# Its approver decides a day in an open request
		refused = correction.mark([{"date": "2031-03-05", "status": "Present"}])
		self.assertEqual((refused["done"], len(refused["failed"])), ([], 1))

	def test_reminder_lists_dates_and_says_who_was_left_out(self):
		mailed = make_paid_employee(self.company, "AuMail", None, self.payable).name
		frappe.db.set_value("Employee", mailed, "personal_email", "aumail@pms-test.example")
		unreachable = make_paid_employee(self.company, "AuNoMail", None, self.payable).name
		# Nobody approves their own leave, and this employee has no manager or department
		alone = make_employee(self.company, "AuAlone", None, roles=["HR User"])
		open_request(
			"Leave Application",
			alone.name,
			self.company,
			"2031-03-12",
			"2031-03-12",
			leave_type=make_leave_type(),
			status="Open",
			leave_approver=alone.user_id,
		)

		with on("2031-03-04"), patch.object(frappe, "sendmail") as sendmail:
			outcome = reminders.Reminders(self.scope).send([mailed, unreachable, alone.name])

		self.assertEqual(outcome["no_email"], [unreachable])
		self.assertEqual(outcome["no_approver"], [alone.name])
		mail = next(
			c.kwargs for c in sendmail.call_args_list if c.kwargs["recipients"] == ["aumail@pms-test.example"]
		)
		self.assertEqual(len(mail["args"]["dates"]), 4)

	def test_structure_is_assigned_and_revised(self):
		new = make_employee(self.company, "AuNew", None, roles=None).name
		name = structures.assign(new, STRUCTURE, START, 1200)
		assignment = frappe.get_doc("Salary Structure Assignment", name)
		self.assertEqual(
			(
				assignment.docstatus,
				assignment.base,
				str(assignment.from_date),
				assignment.payroll_payable_account,
			),
			(1, 1200, START, self.payable),
		)

		raised = make_paid_employee(self.company, "AuRaise", None, self.payable).name
		outcome = structures.revise(
			[raised, new, "NO-SUCH-EMPLOYEE"], "2031-04-01", base_mode="percent", value=10
		)
		self.assertEqual((sorted(outcome["done"]), len(outcome["failed"])), (sorted([raised, new]), 1))
		self.assertEqual((structures.get_latest(raised).base, structures.get_latest(new).base), (1100, 1320))
		# The earlier assignment is kept
		self.assertEqual(frappe.db.get_value("Salary Structure Assignment", name, "docstatus"), 1)

		# Keeping both structure and base would change nothing
		with self.assertRaises(frappe.ValidationError):
			structures.revise([raised], "2031-05-01")

	def test_new_base(self):
		self.assertEqual(
			[structures.new_base(1000, mode, 10) for mode in ("keep", "percent", "flat", "fixed")],
			[1000, 1100, 1010, 10],
		)
		with self.assertRaises(frappe.ValidationError):
			structures.new_base(1000, "flat", -2000)


class TestAutoAttendanceForPayroll(PayrollTestCase):
	"""Apart, as its rule marks attendance for every employee of the structure."""

	def test_rule_can_amend_absences_before_payroll(self):
		frappe.get_doc(
			{
				"doctype": "Payroll Structure Rule",
				"salary_structure": STRUCTURE,
				"auto_attendance": 1,
				"override_absent": 1,
			}
		).insert()
		ann = self.staff[0].name
		absent = attendance(ann, self.company, "2031-03-02", "Absent")
		half_leave = attendance(ann, self.company, "2031-03-03", "Half Day", leave_type=make_leave_type())

		with on("2031-03-05"):
			outcome = auto_attendance.mark_for_payroll(self.company, START, END)

		self.assertEqual(outcome["upgraded"], 1)
		self.assertEqual(
			frappe.db.get_value("Attendance", {"amended_from": absent.name, "docstatus": 1}, "status"),
			"Present",
		)
		# A half day of leave stays as it is
		self.assertEqual(
			frappe.db.get_value("Attendance", half_leave.name, ["status", "docstatus"]), ("Half Day", 1)
		)

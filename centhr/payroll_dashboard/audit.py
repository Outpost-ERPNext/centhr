"""Pre-check audit: what to fix before running payroll, per employee, and payroll holds."""

import frappe
from frappe import _
from frappe.utils import cint, fmt_money, formatdate, getdate

from centhr.api.payroll_run import PAYOUT_VOUCHER_TYPES
from centhr.payroll_dashboard import processing, reminders
from centhr.payroll_dashboard.attendance import AttendanceSummary
from centhr.payroll_dashboard.confidential import RULE
from centhr.payroll_dashboard.scope import Scope

# Shown as cards in this order; "status" is the employee count, the rest are checks
CHECKS = [
	("structure_missing", _("Missing Salary Structure")),
	("structure_inactive", _("Inactive Salary Structure")),
	("joiners", _("New Joiners")),
	("leave", _("Pending Leave Applications")),
	("attendance", _("Attendance & Absences")),
	("checkin", _("Check-in vs Attendance")),
	("negative", _("Negative Salary Safeguard")),
	("dimensions", _("Accounting Dimensions")),
	("bank", _("Bank Details")),
]
# HRMS has no open-ended withholding, so "until released" is this many monthly cycles
UNTIL_RELEASED_CYCLES = 60
SAVEPOINT = "payroll_hold"
SLIP_SAVEPOINT = "payroll_hold_slip"


class PayrollAudit:
	def __init__(self, scope: Scope):
		self.scope = scope

	def run(self) -> dict:
		rows = [frappe._dict(r) for r in self.scope.get_employees()]
		names = [r.name for r in rows]
		attendance = AttendanceSummary(self.scope).summarize(rows)
		pending_leave = self.get_pending_leave(names)
		no_dimensions = self.get_missing_dimensions(names)
		holds = self.get_holds(names)
		reminded = reminders.get_last_sent(names, self.scope)
		self.advance_deductions = processing.get_advance_deductions(
			[r.salary_slip for r in rows if r.salary_slip]
		)

		paid = self.get_paid_entries({r.payroll_entry for r in rows if r.payroll_entry})

		for row in rows:
			# HRMS keeps a slip Submitted after its salary was paid; the payroll entry's payment tells
			row.paid = row.slip_status == "Submitted" and row.payroll_entry in paid
			row.attendance = attendance[row.name]
			row.pending_leaves = pending_leave.get(row.name, [])
			row.issues = self.find_issues(row, pending_leave, no_dimensions)
			row.update(describe_hold(holds.get(row.name)))
			row.reminded_on = reminded.get(row.name)

		cards = [
			{
				"key": "status",
				"label": _("Employee Status"),
				"count": sum(r.status == "Active" for r in rows),
				"info": True,
			}
		]
		# A held salary is not paid this cycle, so what its employee still lacks does not hold payroll up
		for key, label in CHECKS:
			cards.append(
				{"key": key, "label": label, "count": sum(key in r.issues and not r.hold for r in rows)}
			)
		cards.append({"key": "hold", "label": _("On Hold"), "count": sum(bool(r.hold) for r in rows)})
		return {"cards": cards, "rows": rows, "auto_attendance": self.has_auto_attendance()}

	def get_paid_entries(self, entries: set[str]) -> set[str]:
		"""The payroll entries whose bank or cash entry is submitted."""
		if not entries:
			return set()
		rows = frappe.get_all(
			"Journal Entry",
			filters=[
				["Journal Entry Account", "reference_type", "=", "Payroll Entry"],
				["Journal Entry Account", "reference_name", "in", list(entries)],
				["voucher_type", "in", PAYOUT_VOUCHER_TYPES],
				["docstatus", "=", 1],
			],
			fields=["`tabJournal Entry Account`.reference_name as payroll_entry"],
		)
		return {row.payroll_entry for row in rows}

	def has_auto_attendance(self) -> bool:
		"""Whether a salary structure in scope has its attendance marked automatically."""
		return bool(
			frappe.db.exists(RULE, {"auto_attendance": 1, "disabled": 0, **self.scope.company_filter})
		)

	def describe_negative(self, row) -> str:
		"""An advance deduction larger than the salary is the usual cause, so it is named. The
		amounts are left as they are: HR decides whether to spread the recovery."""
		deducted = self.advance_deductions.get(row.salary_slip)
		if not deducted:
			return _("Net pay is zero or negative")
		return _("Net pay is zero or negative; {0} is deducted to recover advances").format(
			fmt_money(deducted, currency=row.currency)
		)

	def find_issues(self, row, pending_leave: dict, no_dimensions: dict) -> dict:
		"""Issue key -> short explanation, for the checks this employee fails."""
		issues = {}
		joined = (
			row.date_of_joining and self.scope.from_date <= getdate(row.date_of_joining) <= self.scope.to_date
		)
		# Everyone in the cycle is due a salary slip, also those who leave in it
		if not row.assignment:
			issues["structure_missing"] = _("No salary structure")
		elif row.structure_inactive:
			issues["structure_inactive"] = _("Salary structure {0} is inactive").format(row.salary_structure)
		if joined and not row.assignment:
			issues["joiners"] = _("Joined this cycle without a salary structure")
		if row.name in pending_leave:
			issues["leave"] = describe_pending_leave(pending_leave[row.name])
		attendance = describe_attendance(row.attendance)
		if attendance:
			issues["attendance"] = attendance
		if row.attendance["checkin_mismatch"]:
			issues["checkin"] = _("{0} day(s) checked in without attendance, or marked Absent").format(
				int(row.attendance["checkin_mismatch"])
			)
		if row.salary_slip and (row.net_pay or 0) <= 0:
			issues["negative"] = self.describe_negative(row)
		if row.name in no_dimensions:
			issues["dimensions"] = _("Missing: {0}").format(", ".join(no_dimensions[row.name]))
		if row.salary_mode == "Bank" and not row.bank_ac_no:
			issues["bank"] = _("Paid by bank without an account number")
		return issues

	def get_pending_leave(self, employees: list[str]) -> dict[str, list]:
		"""Each employee's open leave applications in the cycle, oldest first."""
		if not employees:
			return {}
		rows = frappe.get_all(
			"Leave Application",
			filters={
				"employee": ["in", employees],
				"docstatus": 0,
				"status": "Open",
				"from_date": ["<=", self.scope.to_date],
				"to_date": [">=", self.scope.from_date],
			},
			fields=["name", "employee", "leave_type", "from_date", "to_date", "total_leave_days", "half_day"],
			order_by="from_date asc",
		)
		pending: dict[str, list] = {}
		for row in rows:
			pending.setdefault(row.pop("employee"), []).append(row)
		return pending

	def get_missing_dimensions(self, employees: list[str]) -> dict[str, list[str]]:
		"""What payroll books a salary by and the employee lacks: department, channel, and the payroll
		cost center, which HRMS takes from the employee or else from the department."""
		if not employees:
			return {}
		with_channel = uses_channels()
		fields = ["name", "department", "payroll_cost_center", *(["channel"] if with_channel else [])]
		rows = frappe.get_all("Employee", filters={"name": ["in", employees]}, fields=fields)
		departments = {r.department for r in rows if r.department and not r.payroll_cost_center}
		with_center = set(
			frappe.get_all(
				"Department",
				filters={"name": ["in", list(departments) or [""]], "payroll_cost_center": ["is", "set"]},
				pluck="name",
			)
		)
		missing = {}
		for row in rows:
			lacks = [
				label
				for label, has in (
					(_("department"), row.department),
					(_("channel"), row.channel or not with_channel),
					(_("payroll cost center"), row.payroll_cost_center or row.department in with_center),
				)
				if not has
			]
			if lacks:
				missing[row.name] = lacks
		return missing

	def get_holds(self, employees: list[str]) -> dict:
		"""Salary Withholdings covering the cycle; HRMS marks those employees' slips Withheld."""
		if not employees:
			return {}
		rows = frappe.get_all(
			"Salary Withholding",
			filters={
				"employee": ["in", employees],
				"docstatus": 1,
				"status": "Withheld",
				"from_date": ["<=", self.scope.to_date],
				"to_date": [">=", self.scope.from_date],
			},
			fields=[
				"employee",
				"name",
				"reason_for_withholding_salary",
				"from_date",
				"to_date",
				"number_of_withholding_cycles",
				"owner",
			],
		)
		return {r.employee: r for r in rows}


def describe_pending_leave(applications: list) -> str:
	"""One application in full; several by their leave types and days."""
	if len(applications) == 1:
		leave = applications[0]
		return _("{0}, {1} to {2}, {3} day(s) awaiting approval").format(
			_(leave.leave_type),
			formatdate(leave.from_date),
			formatdate(leave.to_date),
			f"{frappe.utils.flt(leave.total_leave_days):g}",
		)
	types = ", ".join(dict.fromkeys(_(leave.leave_type) for leave in applications))
	days = sum(frappe.utils.flt(leave.total_leave_days) for leave in applications)
	return _("{0} leave applications ({1}), {2} day(s) awaiting approval").format(
		len(applications), types, f"{days:g}"
	)


def describe_attendance(attendance: dict) -> str | None:
	"""Days the cycle still waits for: not marked, absent, or in a request nobody approved yet."""
	parts = [
		text.format(int(attendance[key]))
		for key, text in (
			("checkin_mismatch", _("{0} checked in without attendance")),
			("unmarked", _("{0} unmarked")),
			("absent", _("{0} absent")),
			("pending_leave", _("{0} in open leave applications")),
			("pending_request", _("{0} in open attendance requests")),
		)
		if attendance[key]
	]
	return ", ".join(parts) or None


def describe_hold(hold) -> dict:
	if not hold:
		return {"hold": None, "hold_reason": None}
	cycles = cint(hold.number_of_withholding_cycles) or 1
	return {
		"hold": hold.name,
		"hold_reason": hold.reason_for_withholding_salary,
		"hold_from": hold.from_date,
		"hold_to": hold.to_date,
		"hold_cycles": cycles,
		"hold_until_released": cycles >= UNTIL_RELEASED_CYCLES,
		"hold_by": frappe.db.get_value("User", hold.owner, "full_name") or hold.owner,
	}


def uses_channels() -> bool:
	"""Employees are only asked for a channel on a site that has channels."""
	return frappe.get_meta("Employee").has_field("channel") and bool(
		frappe.db.exists("Channel", {"disabled": 0})
	)


def set_hold(employee: str, scope: Scope, reason: str | None = None, cycles: int | None = 1) -> str:
	"""Withholds the employee's salary from this cycle on: for `cycles` pay cycles, or until it is
	released when `cycles` is 0. The reason is kept on the Salary Withholding. HRMS still makes the
	salary slips of the hold, marked Withheld, and pays them when the hold is released; see
	`update_draft_slips` for a slip made before the hold."""
	reason = (reason or "").strip()
	if not reason:
		frappe.throw(_("Say why this salary is put on hold."), title=_("Reason Missing"))
	cycles = cint(cycles)
	if cycles < 0 or cycles > UNTIL_RELEASED_CYCLES:
		frappe.throw(_("Hold a salary for 1 to {0} pay cycles.").format(UNTIL_RELEASED_CYCLES))
	doc = frappe.get_doc(
		{
			"doctype": "Salary Withholding",
			"employee": employee,
			"from_date": scope.from_date,
			"payroll_frequency": "Monthly",
			"number_of_withholding_cycles": cycles or UNTIL_RELEASED_CYCLES,
			"reason_for_withholding_salary": reason,
		}
	).insert()
	doc.submit()
	return doc.name


def set_holds(employees: list[str], scope: Scope, reason: str | None = None, cycles: int | None = 1) -> dict:
	"""Hold several salaries for the same reason; an employee already on hold in the cycle is skipped,
	and one that cannot be held does not stop the others."""
	already = PayrollAudit(scope).get_holds(employees)
	done, failed = [], []
	for employee in employees:
		if employee in already:
			failed.append({"name": employee, "error": _("Already on hold in this cycle")})
			continue
		frappe.db.savepoint(SAVEPOINT)
		try:
			set_hold(employee, scope, reason, cycles)
			update_draft_slips(employee, scope.from_date, scope.to_date)
			done.append(employee)
		except Exception as e:
			frappe.db.rollback(save_point=SAVEPOINT)
			failed.append({"name": employee, "error": frappe.utils.strip_html(str(e))})
	frappe.clear_messages()
	return {"done": done, "failed": failed}


def update_draft_slips(employee: str, from_date, to_date) -> dict:
	"""HRMS decides whether a salary slip is withheld when the slip is saved, so a draft slip made
	before a hold was set or released is saved again. Saving recalculates the slip; a slip that cannot
	be saved is reported and left as it was. The slip's link to its hold is cleared first: links are
	checked before HRMS looks the hold up again, and a released hold is cancelled. The slip's payroll
	entry is told too, as HRMS does when it fills the entry: it offers to release withheld salaries by it."""
	names = frappe.get_all(
		"Salary Slip",
		filters={
			"employee": employee,
			"docstatus": 0,
			"start_date": ["<=", to_date],
			"end_date": [">=", from_date],
		},
		pluck="name",
	)
	done, failed = [], []
	for name in names:
		frappe.db.savepoint(SLIP_SAVEPOINT)
		try:
			slip = frappe.get_doc("Salary Slip", name)
			slip.update({"salary_withholding": None, "salary_withholding_cycle": None})
			slip.save()
			mark_withheld_on_entry(slip)
			done.append(name)
		except Exception as e:
			frappe.db.rollback(save_point=SLIP_SAVEPOINT)
			failed.append({"name": name, "error": frappe.utils.strip_html(str(e))})
	return {"done": done, "failed": failed}


def mark_withheld_on_entry(slip) -> None:
	"""Sets the employee's row of the slip's payroll entry withheld while the slip is."""
	if not slip.payroll_entry:
		return
	frappe.db.set_value(
		"Payroll Employee Detail",
		{"parenttype": "Payroll Entry", "parent": slip.payroll_entry, "employee": slip.employee},
		"is_salary_withheld",
		int(slip.status == "Withheld"),
		update_modified=False,
	)


def release_hold(withholding: str) -> dict:
	"""Cancels the hold; the employee's draft slips in its period are no longer withheld."""
	doc = frappe.get_doc("Salary Withholding", withholding)
	doc.cancel()
	return update_draft_slips(doc.employee, doc.from_date, doc.to_date)


def release_holds(withholdings: list[str]) -> dict:
	"""Release several holds; one that cannot be released does not stop the others."""
	done, failed = [], []
	for name in withholdings:
		frappe.db.savepoint(SAVEPOINT)
		try:
			release_hold(name)
			done.append(name)
		except Exception as e:
			frappe.db.rollback(save_point=SAVEPOINT)
			failed.append({"name": name, "error": frappe.utils.strip_html(str(e))})
	frappe.clear_messages()
	return {"done": done, "failed": failed}

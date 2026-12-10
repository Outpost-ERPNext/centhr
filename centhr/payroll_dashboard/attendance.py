"""Attendance of each employee in the pay cycle, as payroll will count it."""

from collections import defaultdict

import frappe
from erpnext.setup.doctype.employee.employee import get_holiday_list_for_employee
from frappe import _
from frappe.utils import add_days, flt, getdate, today
from frappe.utils.xlsxutils import build_xlsx_response

from centhr.payroll_dashboard.scope import Scope

COUNTED = ("present", "work_from_home", "half_day", "paid_leave", "unpaid_leave", "absent")
# The code of each kind of day in the register
CODES = {
	"present": "P",
	"work_from_home": "WFH",
	"half_day": "HD",
	"paid_leave": "L",
	"unpaid_leave": "LWP",
	"absent": "A",
	"pending_leave": "PLA",
	"pending_request": "ARR",
	"holiday": "WO",
	"unmarked": "-",
}
# Employee columns of the attendance summary, before its counts
EMPLOYEE_FIELDS = (
	"name",
	"employee_name",
	"company",
	"department",
	"designation",
	"salary_slip",
	"slip_status",
)
SUMMARY_COLUMNS = (
	("Working", "working_days"),
	("Present", "present"),
	("WFH", "work_from_home"),
	("Half Day", "half_day"),
	("Paid Leave", "paid_leave"),
	("LWP", "unpaid_leave"),
	("Absent", "absent"),
	("Unmarked", "unmarked"),
	("Checked In, No Attendance", "checkin_mismatch"),
	("Awaiting Approval", "pending"),
	("Paid Days", "paid_days"),
)
REGISTER_TOTALS = (
	("P", "present"),
	("WFH", "work_from_home"),
	("HD", "half_day"),
	("L", "paid_leave"),
	("LWP", "unpaid_leave"),
	("A", "absent"),
	("WO", "holidays"),
	("Unmarked", "unmarked"),
	("%", "percent"),
)
# Days without attendance that a request covers; they wait for an approver, not for the employee
PENDING = ("pending_leave", "pending_request")


class AttendanceSummary:
	"""Working days are the cycle's days without holidays, within the employee's joining and leaving dates.
	Days still to come are not counted as unmarked, and neither are days in a leave application or an
	attendance request that still waits for approval."""

	def __init__(self, scope: Scope):
		self.scope = scope
		self.until = min(scope.to_date, getdate(today()))
		self.unpaid_types = set(frappe.get_all("Leave Type", filters={"is_lwp": 1}, pluck="name"))
		self.holiday_cache: dict[str, set] = {}

	def summarize(self, employees: list) -> dict[str, dict]:
		"""Per employee name; `employees` rows need name, date_of_joining and relieving_date."""
		names = [e.name for e in employees]
		marks = self.get_marks(names)
		pending = self.get_pending(names)
		checkins = self.get_checkin_days(names)
		return {
			e.name: self.summarize_one(
				e, marks.get(e.name, {}), pending.get(e.name, {}), checkins.get(e.name, set())
			)
			for e in employees
		}

	def summarize_one(self, employee, marks: dict, pending: dict, checkins: set) -> dict:
		holidays = self.get_holidays(employee.name)
		start = max(self.scope.from_date, getdate(employee.date_of_joining or self.scope.from_date))
		end = min(self.scope.to_date, getdate(employee.relieving_date or self.scope.to_date))
		working = [d for d in days_between(start, end) if d not in holidays]

		counts = dict.fromkeys(COUNTED, 0.0)
		for day in working:
			kind = marks.get(day)
			if kind:
				counts[kind] += 1
		waiting = dict.fromkeys(PENDING, 0)
		unmarked = 0
		for day in working:
			if day > self.until or day in marks:
				continue
			if day in pending:
				waiting[pending[day]] += 1
			else:
				unmarked += 1
		# Checked in, yet without attendance or marked Absent: the check-in never became attendance
		mismatch = sum(1 for day in working if day in checkins and marks.get(day, "absent") == "absent")
		paid_days = (
			counts["present"] + counts["work_from_home"] + counts["paid_leave"] + counts["half_day"] * 0.5
		)
		return {
			**counts,
			**waiting,
			"working_days": len(working),
			"unmarked": unmarked,
			"checkin_mismatch": mismatch,
			"holidays": len([d for d in days_between(start, end) if d in holidays]),
			"paid_days": paid_days,
		}

	def register(self, employees: list) -> dict:
		"""The cycle as a day grid: per employee, the code of each date and the totals. A date before joining,
		after leaving or still to come has no code. `employees` rows need name, employee_name, department,
		date_of_joining and relieving_date."""
		names = [e.name for e in employees]
		records = self.get_records(names)
		pending = self.get_pending(names)
		checkins = self.get_checkin_days(names)
		dates = list(days_between(self.scope.from_date, self.scope.to_date))
		rows = []
		for e in employees:
			own = records.get(e.name, {})
			marks = {day: self.kind(row) for day, row in own.items()}
			totals = self.summarize_one(e, marks, pending.get(e.name, {}), checkins.get(e.name, set()))
			holidays = self.get_holidays(e.name)
			start, end = self.employment(e)
			days = {}
			for day in dates:
				if not start <= day <= end:
					continue
				code = self.day_code(day, marks.get(day), day in holidays, pending.get(e.name, {}).get(day))
				if code:
					record = own.get(day)
					days[str(day)] = {
						"code": code,
						"attendance": record.name if record else None,
						# Checked in, yet without attendance or marked Absent
						"mismatch": day in checkins.get(e.name, set())
						and day not in holidays
						and marks.get(day, "absent") == "absent",
					}
			rows.append(
				{
					"name": e.name,
					"employee_name": e.employee_name,
					"department": e.get("department"),
					"days": days,
					"totals": {**totals, "percent": percent(totals)},
				}
			)
		holiday_sets = [self.get_holidays(e.name) for e in employees]
		return {
			"dates": [
				{
					"date": str(day),
					"weekday": day.strftime("%a"),
					"is_off_for_all": bool(holiday_sets) and all(day in h for h in holiday_sets),
				}
				for day in dates
			],
			"rows": rows,
		}

	def day_code(self, day, kind: str | None, holiday: bool, pending: str | None) -> str | None:
		if kind:
			return CODES[kind]
		if holiday:
			return CODES["holiday"]
		if pending:
			return CODES[pending]
		return CODES["unmarked"] if day <= self.until else None

	def employment(self, employee) -> tuple:
		"""The first and last day of the cycle the employee works for the company."""
		start = max(self.scope.from_date, getdate(employee.date_of_joining or self.scope.from_date))
		end = min(self.scope.to_date, getdate(employee.relieving_date or self.scope.to_date))
		return start, end

	def get_records(self, employees: list[str]) -> dict[str, dict]:
		"""Each employee's submitted attendance as {date: row}."""
		records: dict[str, dict] = defaultdict(dict)
		if not employees:
			return records
		for row in frappe.get_all(
			"Attendance",
			filters={
				"employee": ["in", employees],
				"docstatus": 1,
				"attendance_date": ["between", [self.scope.from_date, self.scope.to_date]],
			},
			fields=["name", "employee", "attendance_date", "status", "leave_type"],
		):
			records[row.employee][getdate(row.attendance_date)] = row
		return records

	def get_marks(self, employees: list[str]) -> dict[str, dict]:
		"""Each employee's attendance as {date: kind}."""
		marks: dict[str, dict] = defaultdict(dict)
		if not employees:
			return marks
		rows = frappe.get_all(
			"Attendance",
			filters={
				"employee": ["in", employees],
				"docstatus": 1,
				"attendance_date": ["between", [self.scope.from_date, self.scope.to_date]],
			},
			fields=["employee", "attendance_date", "status", "leave_type"],
		)
		for row in rows:
			marks[row.employee][getdate(row.attendance_date)] = self.kind(row)
		return marks

	def get_pending(self, employees: list[str]) -> dict[str, dict]:
		"""Each employee's days in an open leave application or a draft attendance request, as
		{date: kind}. A day in both counts as leave."""
		pending: dict[str, dict] = defaultdict(dict)
		if not employees:
			return pending
		for kind, doctype, extra in (
			("pending_request", "Attendance Request", {}),
			("pending_leave", "Leave Application", {"status": "Open"}),
		):
			rows = frappe.get_all(
				doctype,
				filters={
					"employee": ["in", employees],
					"docstatus": 0,
					"from_date": ["<=", self.scope.to_date],
					"to_date": [">=", self.scope.from_date],
					**extra,
				},
				fields=["employee", "from_date", "to_date"],
			)
			for row in rows:
				start, end = max(row.from_date, self.scope.from_date), min(row.to_date, self.scope.to_date)
				pending[row.employee].update(dict.fromkeys(days_between(start, end), kind))
		return pending

	def get_checkin_days(self, employees: list[str]) -> dict[str, set]:
		"""The days each employee checked in on."""
		days: dict[str, set] = defaultdict(set)
		if not employees:
			return days
		for row in frappe.get_all(
			"Employee Checkin",
			filters={
				"employee": ["in", employees],
				"time": ["between", [self.scope.from_date, add_days(self.scope.to_date, 1)]],
			},
			fields=["employee", "time"],
		):
			days[row.employee].add(getdate(row.time))
		return days

	def kind(self, row) -> str:
		if row.status == "On Leave":
			return "unpaid_leave" if row.leave_type in self.unpaid_types else "paid_leave"
		return {"Present": "present", "Work From Home": "work_from_home", "Half Day": "half_day"}.get(
			row.status, "absent"
		)

	def get_holidays(self, employee: str) -> set:
		holiday_list = get_holiday_list_for_employee(
			employee, raise_exception=False, as_on=self.scope.from_date
		)
		if not holiday_list:
			return set()
		if holiday_list not in self.holiday_cache:
			dates = frappe.get_all(
				"Holiday",
				filters={
					"parent": holiday_list,
					"holiday_date": ["between", [self.scope.from_date, self.scope.to_date]],
				},
				pluck="holiday_date",
			)
			self.holiday_cache[holiday_list] = {getdate(d) for d in dates}
		return self.holiday_cache[holiday_list]


def days_between(start, end):
	day = getdate(start)
	while day <= getdate(end):
		yield day
		day = add_days(day, 1)


def percent(totals: dict) -> float:
	"""The share of working days that are paid."""
	return round(flt(totals["paid_days"]) * 100 / totals["working_days"], 1) if totals["working_days"] else 0


def get_rows(scope: Scope) -> list[dict]:
	"""The cycle's employees the user may see, each with the attendance payroll will count."""
	rows = [frappe._dict(r) for r in scope.get_employees()]
	summary = AttendanceSummary(scope).summarize(rows)
	return [{key: row.get(key) for key in EMPLOYEE_FIELDS} | summary[row.name] for row in rows]


def get_register(scope: Scope, department: str | None = None, employees: list[str] | None = None) -> dict:
	rows = [frappe._dict(r) for r in scope.get_employees()]
	if department:
		rows = [r for r in rows if r.department == department]
	if employees is not None:
		wanted = set(employees)
		rows = [r for r in rows if r.name in wanted]
	return AttendanceSummary(scope).register(rows)


def get_checkin_mismatch(scope: Scope) -> dict:
	"""Employees whose check-ins of the cycle did not become attendance, and on how many days. Only
	employees who checked in at all are summarised, so this stays quick."""
	rows = [frappe._dict(r) for r in scope.get_employees()]
	summary = AttendanceSummary(scope)
	checked_in = summary.get_checkin_days([r.name for r in rows])
	counts = summary.summarize([r for r in rows if r.name in checked_in])
	mismatched = {name: c["checkin_mismatch"] for name, c in counts.items() if c["checkin_mismatch"]}
	return {"employees": len(mismatched), "days": sum(mismatched.values()), "names": sorted(mismatched)}


def export(scope: Scope, view: str = "summary", employees: list[str] | None = None) -> None:
	"""The tab as an Excel file: the summary, or the register with a column per date. `employees` keeps
	the rows and order the page shows."""
	order = {name: index for index, name in enumerate(employees or [])}
	keep = (lambda name: name in order) if employees is not None else (lambda name: True)
	sort = (lambda row: order[row["name"]]) if employees is not None else (lambda row: 0)
	header = [_("Employee ID"), _("Employee Name"), _("Department")]
	if view == "register":
		register = get_register(scope, employees=employees)
		dates = register["dates"]
		header += [f"{int(d['date'][8:])} {_(d['weekday'])}" for d in dates] + [
			_(label) for label, _key in REGISTER_TOTALS
		]
		data = [
			[row["name"], row["employee_name"], row["department"]]
			+ [row["days"].get(d["date"], {}).get("code") for d in dates]
			+ [row["totals"][key] for _label, key in REGISTER_TOTALS]
			for row in sorted(register["rows"], key=sort)
		]
		title = _("Attendance register")
	else:
		header += [_(label) for label, _key in SUMMARY_COLUMNS]
		data = [
			[row["name"], row["employee_name"], row["department"]]
			+ [
				row["pending_leave"] + row["pending_request"] if key == "pending" else row[key]
				for _label, key in SUMMARY_COLUMNS
			]
			for row in sorted((r for r in get_rows(scope) if keep(r["name"])), key=sort)
		]
		title = _("Attendance summary")
	build_xlsx_response(
		[header, *data], f"{title} {scope.company or _('All Companies')} {scope.from_date} to {scope.to_date}"
	)

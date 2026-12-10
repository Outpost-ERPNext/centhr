"""Automatic attendance: employees on a salary structure marked for it are Present on every working
day nobody recorded. A rule can also turn their Absent and Half Day attendance into Present. The rules
are Payroll Structure Rule documents."""

import frappe
from frappe import _
from frappe.utils import get_first_day, get_last_day, getdate, today

from centhr.payroll_dashboard.attendance import AttendanceSummary, days_between
from centhr.payroll_dashboard.confidential import RULE
from centhr.payroll_dashboard.permissions import may_act_for
from centhr.payroll_dashboard.scope import Scope

SAVEPOINT = "auto_attendance"


class AutoAttendance:
	def __init__(self, scope: Scope):
		self.scope = scope
		self.until = min(scope.to_date, getdate(today()))
		self.summary = AttendanceSummary(scope)
		# Amending cancels submitted attendance, so the user must be allowed to; the daily job runs as
		# Administrator
		self.may_amend = (
			may_act_for("Attendance", "cancel", scope.company)
			if scope.company
			else frappe.has_permission("Attendance", "cancel")
		)

	def run(self) -> dict:
		"""Mark Present where there is no attendance yet. Holidays, days outside the employee's time
		with the company, days to come and days in an open leave application or attendance request
		are left alone, and so is every day that has attendance of any kind; except that a rule with
		`override_absent` has submitted Absent and Half Day attendance amended to Present. Leave is
		never touched."""
		employees = self.get_employees()
		names = [e.name for e in employees]
		marked = self.get_marked(names)
		pending = self.summary.get_pending(names)
		outcome = {"employees": len(employees), "created": 0, "upgraded": 0, "skipped": 0}
		for employee in employees:
			days = marked.get(employee.name, {})
			waiting = pending.get(employee.name, {})
			for day in self.get_working_days(employee):
				if day in waiting:
					continue
				attendance = days.get(day)
				if not attendance:
					outcome["created" if self.mark(employee, day) else "skipped"] += 1
				elif employee.override_absent and may_upgrade(attendance):
					upgraded = self.may_amend and self.upgrade(attendance)
					outcome["upgraded" if upgraded else "skipped"] += 1
		return outcome

	def get_employees(self) -> list:
		"""Employees whose salary structure, as assigned by the end of the cycle, marks attendance,
		each with whether their rule also overrides Absent and Half Day."""
		rules = frappe.get_all(
			RULE,
			filters={"auto_attendance": 1, "disabled": 0, **self.scope.company_filter},
			fields=["salary_structure", "override_absent"],
		)
		overrides = {rule.salary_structure: rule.override_absent for rule in rules}
		structures = list(overrides)
		if not structures:
			return []
		latest = {}
		for row in frappe.get_all(
			"Salary Structure Assignment",
			filters={**self.scope.company_filter, "docstatus": 1, "from_date": ["<=", self.scope.to_date]},
			fields=["employee", "salary_structure"],
			order_by="from_date asc",
		):
			latest[row.employee] = row.salary_structure
		on_rule = [employee for employee, structure in latest.items() if structure in structures]
		employees = frappe.get_all(
			"Employee",
			filters={"name": ["in", on_rule or [""]]},
			or_filters=[["status", "=", "Active"], ["relieving_date", ">=", self.scope.from_date]],
			fields=["name", "company", "date_of_joining", "relieving_date"],
		)
		for employee in employees:
			employee.override_absent = overrides.get(latest[employee.name])
		return employees

	def get_marked(self, employees: list[str]) -> dict[str, dict]:
		"""Employee -> day -> its attendance, draft or submitted. Only a submitted Absent or Half Day
		day can be changed, and only by a rule that overrides them."""
		marked: dict[str, dict] = {}
		for row in frappe.get_all(
			"Attendance",
			filters={
				"employee": ["in", employees or [""]],
				"docstatus": ["!=", 2],
				"attendance_date": ["between", [self.scope.from_date, self.scope.to_date]],
			},
			fields=[
				"name",
				"employee",
				"attendance_date",
				"status",
				"docstatus",
				"leave_type",
				"leave_application",
			],
		):
			marked.setdefault(row.employee, {})[getdate(row.attendance_date)] = row
		return marked

	def get_working_days(self, employee) -> list:
		holidays = self.summary.get_holidays(employee.name)
		start = max(self.scope.from_date, getdate(employee.date_of_joining or self.scope.from_date))
		end = min(self.until, getdate(employee.relieving_date or self.until))
		return [day for day in days_between(start, end) if day not in holidays]

	def mark(self, employee, day) -> bool:
		"""HRMS has the last word: it refuses a duplicate and turns a day of approved leave into leave."""
		frappe.db.savepoint(SAVEPOINT)
		try:
			attendance = frappe.get_doc(
				{
					"doctype": "Attendance",
					"employee": employee.name,
					"company": employee.company,
					"attendance_date": day,
					"status": "Present",
				}
			)
			attendance.flags.ignore_permissions = True
			attendance.insert()
			attendance.submit()
			return True
		except frappe.ValidationError:
			frappe.db.rollback(save_point=SAVEPOINT)
			frappe.clear_messages()
			return False

	def upgrade(self, attendance) -> bool:
		"""Amends the Absent or Half Day attendance to Present, so the record keeps what it was."""
		frappe.db.savepoint(SAVEPOINT)
		try:
			old = frappe.get_doc("Attendance", attendance.name)
			old.flags.ignore_permissions = True
			old.cancel()
			new = frappe.copy_doc(old)
			# copy_doc keeps the cancelled docstatus under tests; an amendment always starts as a draft
			new.update({"amended_from": old.name, "status": "Present", "docstatus": 0})
			new.flags.ignore_permissions = True
			new.insert()
			new.submit()
			return True
		except frappe.ValidationError:
			frappe.db.rollback(save_point=SAVEPOINT)
			frappe.clear_messages()
			return False


def may_upgrade(attendance) -> bool:
	"""Submitted Absent or Half Day that no leave stands behind; a half day of leave stays as it is."""
	return (
		attendance.docstatus == 1
		and attendance.status in ("Absent", "Half Day")
		and not attendance.leave_type
		and not attendance.leave_application
	)


def mark_for_payroll(company: str, from_date, to_date) -> dict:
	"""Run before payroll is generated, so the salary slips count the attendance the rules ask for. The
	caller has checked that the user may generate payroll for the company; the attendance is marked on
	their behalf. Absences are amended only when the user may cancel attendance."""
	return AutoAttendance(Scope.make(from_date, to_date, company)).run()


def mark(scope: Scope) -> dict:
	"""The audit's action; the user needs the right to create attendance for the company. Without a
	company, the companies the user may create attendance for are marked."""
	frappe.has_permission("Attendance", "create", throw=True)
	if scope.company:
		companies = [scope.company]
	else:
		companies = frappe.get_all(
			RULE, filters={"auto_attendance": 1, "disabled": 0}, pluck="company", distinct=True
		)
	allowed = [company for company in filter(None, companies) if may_act_for("Attendance", "create", company)]
	if scope.company and not allowed:
		frappe.throw(
			_("You do not have permission to mark attendance for {0}.").format(scope.company),
			frappe.PermissionError,
		)
	outcome = {"employees": 0, "created": 0, "upgraded": 0, "skipped": 0}
	for company in allowed:
		for key, count in AutoAttendance(Scope(company, scope.from_date, scope.to_date)).run().items():
			outcome[key] += count
	return outcome


def mark_current_cycles() -> None:
	"""Daily: mark the current pay cycle of every company that has an auto-attendance rule."""
	from centhr.api.attendance import get_payroll_cycle

	companies = frappe.get_all(
		RULE, filters={"auto_attendance": 1, "disabled": 0}, pluck="company", distinct=True
	)
	for company in filter(None, companies):
		# Without a pay cycle of its own, the company is paid by calendar month
		cycle = get_payroll_cycle(company, today()) or {
			"from_date": get_first_day(today()),
			"to_date": get_last_day(today()),
		}
		AutoAttendance(Scope.make(cycle["from_date"], cycle["to_date"], company)).run()

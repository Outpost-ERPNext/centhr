"""Attendance from check-ins: an employee who checked in on a working day, yet has no attendance for it
or is marked Absent, is marked Present with the day's first and last check-in as in and out time.

Only `Employee Checkin` records are read, so any device or app that records check-ins in HRMS works.
HRMS's own shift-based auto attendance skips check-ins that are linked to an attendance, so the
check-ins of each synced day are linked to it and are not marked twice."""

from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import add_days, getdate, time_diff_in_hours

from centhr.payroll_dashboard.attendance import AttendanceSummary, days_between
from centhr.payroll_dashboard.mark_attendance import AttendanceCorrection
from centhr.payroll_dashboard.scope import Scope

SAVEPOINT = "checkin_sync"


class CheckinSync:
	def __init__(self, scope: Scope):
		self.scope = scope
		self.summary = AttendanceSummary(scope)

	def get_days(self, employees: list[str] | None = None) -> dict[str, list]:
		"""Employee -> the days to sync: working days up to today with a check-in and no attendance,
		or attendance marked Absent. Holidays and days in a leave application or attendance request
		that waits for approval are left out. `employees` narrows the cycle's employees."""
		rows = [frappe._dict(r) for r in self.scope.get_employees()]
		if employees is not None:
			rows = [r for r in rows if r.name in set(employees)]
		names = [r.name for r in rows]
		marks = self.summary.get_marks(names)
		pending = self.summary.get_pending(names)
		checkins = self.summary.get_checkin_days(names)
		days = {}
		for row in rows:
			holidays = self.summary.get_holidays(row.name)
			start = max(self.scope.from_date, getdate(row.date_of_joining or self.scope.from_date))
			end = min(self.summary.until, getdate(row.relieving_date or self.summary.until))
			found = [
				day
				for day in days_between(start, end)
				if day in checkins.get(row.name, set())
				and day not in holidays
				and day not in pending.get(row.name, {})
				and marks.get(row.name, {}).get(day, "absent") == "absent"
			]
			if found:
				days[row.name] = found
		return days

	def sync(self, employees: list[str] | None = None) -> dict:
		"""Marks Present every day `get_days` finds; a day that fails does not stop the others."""
		frappe.has_permission("Attendance", "create", throw=True)
		to_sync = self.get_days(employees)
		punches = self.get_punches(list(to_sync))
		synced, failed = [], []
		for employee, days in to_sync.items():
			correction = AttendanceCorrection(employee, self.scope)
			for day in days:
				frappe.db.savepoint(SAVEPOINT)
				try:
					day_punches = punches[employee][day]
					attendance = correction.mark_day(day, "Present", get_times(day_punches))
					link_checkins(day_punches, attendance)
					synced.append({"employee": employee, "date": day})
				except Exception as e:
					frappe.db.rollback(save_point=SAVEPOINT)
					failed.append({"name": f"{employee} {day}", "error": frappe.utils.strip_html(str(e))})
		frappe.clear_messages()
		return {
			"employees": len({row["employee"] for row in synced}),
			"days": len(synced),
			"failed": failed,
		}

	def get_punches(self, employees: list[str]) -> dict[str, dict]:
		"""Employee -> day -> that day's check-ins, earliest first."""
		punches: dict[str, dict] = defaultdict(lambda: defaultdict(list))
		if not employees:
			return punches
		for row in frappe.get_all(
			"Employee Checkin",
			filters={
				"employee": ["in", employees],
				"time": ["between", [self.scope.from_date, add_days(self.scope.to_date, 1)]],
			},
			fields=["name", "employee", "time", "shift", "attendance"],
			order_by="time asc",
		):
			punches[row.employee][getdate(row.time)].append(row)
		return punches


def get_times(punches: list) -> dict:
	"""In time from the first check-in, out time and hours from the last when there are two or more."""
	first, last = punches[0], punches[-1]
	details = {"in_time": first.time, "shift": first.shift or None}
	if len(punches) > 1:
		details.update(
			{"out_time": last.time, "working_hours": round(time_diff_in_hours(last.time, first.time), 2)}
		)
	return details


def link_checkins(punches: list, attendance: str) -> None:
	unlinked = [row.name for row in punches if not row.attendance]
	if unlinked:
		frappe.db.set_value("Employee Checkin", {"name": ["in", unlinked]}, "attendance", attendance)


def sync(scope: Scope, employees: list[str] | None = None) -> dict:
	"""Marks Present the days employees of the cycle checked in on without attendance, or marked Absent.
	Without `employees`, everyone in the cycle the user may see."""
	if employees is not None and not employees:
		frappe.throw(_("Choose the employees whose check-ins to turn into attendance."))
	return CheckinSync(scope).sync(employees)

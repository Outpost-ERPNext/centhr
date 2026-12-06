"""HR marks or corrects an employee's attendance from the audit, one day at a time."""

import frappe
from frappe import _
from frappe.utils import getdate

from centhr.payroll_dashboard.attendance import AttendanceSummary, days_between
from centhr.payroll_dashboard.scope import Scope

STATUSES = ("Present", "Absent", "Half Day", "Work From Home")
SAVEPOINT = "mark_attendance"


class AttendanceCorrection:
	"""The working days of a cycle that hold payroll up for one employee: days without attendance and
	days marked Absent, with the employee's first check-in of each. Days in an open leave application
	or attendance request wait for their approver, so they are not offered."""

	def __init__(self, employee: str, scope: Scope):
		self.employee = frappe.get_doc("Employee", employee)
		self.employee.check_permission("read")
		self.scope = scope
		self.summary = AttendanceSummary(scope)

	def get_days(self) -> list[dict]:
		name = self.employee.name
		marks = self.get_attendance()
		pending = self.summary.get_pending([name]).get(name, {})
		checkins = self.get_first_checkins()
		days = []
		for day in self.get_working_days():
			mark = marks.get(day)
			if day in pending or (mark and mark.status != "Absent"):
				continue
			days.append(
				{
					"date": day,
					"status": mark.status if mark else None,
					"attendance": mark.name if mark else None,
					"checkin": checkins.get(day),
				}
			)
		return days

	def mark(self, days: list[dict]) -> dict:
		"""Marks each {date, status}; one day that fails does not stop the others."""
		frappe.has_permission("Attendance", "create", throw=True)
		done, failed = [], []
		for day in days:
			frappe.db.savepoint(SAVEPOINT)
			try:
				self.mark_day(getdate(day["date"]), day["status"])
				done.append(str(day["date"]))
			except Exception as e:
				frappe.db.rollback(save_point=SAVEPOINT)
				failed.append({"name": str(day["date"]), "error": frappe.utils.strip_html(str(e))})
		frappe.clear_messages()
		return {"done": done, "failed": failed}

	def mark_day(self, day, status: str) -> None:
		"""A day marked Absent is cancelled and amended, so the record shows who changed it."""
		if status not in STATUSES:
			frappe.throw(_("Attendance can be marked {0}.").format(", ".join(STATUSES)))
		existing = frappe.db.get_value(
			"Attendance",
			{"employee": self.employee.name, "attendance_date": day, "docstatus": ["<", 2]},
			["name", "docstatus", "status"],
			as_dict=True,
		)
		if existing and existing.status == status and existing.docstatus == 1:
			return
		if existing and existing.docstatus == 0:
			doc = frappe.get_doc("Attendance", existing.name)
			doc.status = status
			doc.save()
		elif existing:
			old = frappe.get_doc("Attendance", existing.name)
			old.cancel()
			doc = frappe.copy_doc(old)
			doc.update({"amended_from": old.name, "status": status})
			doc.insert()
		else:
			doc = frappe.get_doc(
				{
					"doctype": "Attendance",
					"employee": self.employee.name,
					"company": self.employee.company,
					"attendance_date": day,
					"status": status,
				}
			).insert()
		doc.submit()

	def get_attendance(self) -> dict:
		rows = frappe.get_all(
			"Attendance",
			filters={
				"employee": self.employee.name,
				"docstatus": 1,
				"attendance_date": ["between", [self.scope.from_date, self.scope.to_date]],
			},
			fields=["name", "attendance_date", "status"],
		)
		return {getdate(row.attendance_date): row for row in rows}

	def get_first_checkins(self) -> dict:
		first = {}
		for time in frappe.get_all(
			"Employee Checkin",
			filters={
				"employee": self.employee.name,
				"time": ["between", [self.scope.from_date, frappe.utils.add_days(self.scope.to_date, 1)]],
			},
			order_by="time asc",
			pluck="time",
		):
			first.setdefault(getdate(time), time)
		return first

	def get_working_days(self) -> list:
		"""Days up to today, within the employee's time with the company, without holidays."""
		holidays = self.summary.get_holidays(self.employee.name)
		start = max(self.scope.from_date, getdate(self.employee.date_of_joining or self.scope.from_date))
		end = min(self.summary.until, getdate(self.employee.relieving_date or self.summary.until))
		return [day for day in days_between(start, end) if day not in holidays]

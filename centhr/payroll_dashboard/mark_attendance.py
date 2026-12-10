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
	or attendance request wait for their approver: they are listed with their document, but cannot be
	marked here."""

	def __init__(self, employee: str, scope: Scope):
		self.employee = frappe.get_doc("Employee", employee)
		self.employee.check_permission("read")
		self.scope = scope
		self.summary = AttendanceSummary(scope)

	def get_days(self, include_holidays: bool = False) -> list[dict]:
		"""With `include_holidays`, holidays without attendance are listed too (as `holiday`), so work
		done on one can be recorded."""
		marks = self.get_attendance()
		pending = self.get_pending_documents()
		checkins = self.get_first_checkins()
		holidays = self.summary.get_holidays(self.employee.name)
		days = []
		for day in self.get_working_days(include_holidays):
			mark = marks.get(day)
			if mark and mark.status != "Absent":
				continue
			days.append(
				{
					"date": day,
					"status": mark.status if mark else None,
					"attendance": mark.name if mark else None,
					"checkin": checkins.get(day),
					"holiday": day in holidays,
					# A day in a request waits for its approver; HR cannot mark it here
					**pending.get(day, {}),
				}
			)
		return days

	def get_breakdown(self) -> list[dict]:
		"""Each day of the cycle up to today that is not plainly worked, by what it is: holiday,
		half_day, absent, unmarked, checkin_mismatch (checked in, yet unmarked or Absent), or
		pending_leave / pending_request (waiting for an approver)."""
		marks = self.get_attendance()
		pending = self.get_pending_documents()
		checkins = self.get_first_checkins()
		holidays = self.summary.get_holidays(self.employee.name)
		days = []
		for day in self.get_working_days(include_holidays=True):
			mark = marks.get(day)
			status = mark.status if mark else None
			entry = {
				"date": day,
				"status": status,
				"attendance": mark.name if mark else None,
				"checkin": checkins.get(day),
			}
			if day in holidays and not mark:
				kind = "holiday"
			elif status in (None, "Absent") and day in checkins:
				kind = "checkin_mismatch"
			elif status == "Absent":
				kind = "absent"
			elif status == "Half Day":
				kind = "half_day"
			elif status:
				continue
			elif day in pending:
				kind = f"pending_{pending[day]['pending']}"
				entry.update(pending[day])
			else:
				kind = "unmarked"
			days.append({**entry, "kind": kind})
		return days

	def get_pending_documents(self) -> dict:
		"""Days in an open leave application or a draft attendance request, with the document; a day
		in both shows the leave application."""
		pending = {}
		for kind, doctype, extra in (
			("request", "Attendance Request", {}),
			("leave", "Leave Application", {"status": "Open"}),
		):
			for row in frappe.get_all(
				doctype,
				filters={
					"employee": self.employee.name,
					"docstatus": 0,
					"from_date": ["<=", self.scope.to_date],
					"to_date": [">=", self.scope.from_date],
					**extra,
				},
				fields=["name", "from_date", "to_date"],
			):
				start, end = max(row.from_date, self.scope.from_date), min(row.to_date, self.scope.to_date)
				for day in days_between(start, end):
					pending[day] = {"pending": kind, "doctype": doctype, "document": row.name}
		return pending

	def mark(self, days: list[dict]) -> dict:
		"""Marks each {date, status}; one day that fails does not stop the others. A day that waits for
		an approver is refused: the request decides it."""
		frappe.has_permission("Attendance", "create", throw=True)
		pending = self.get_pending_documents()
		done, failed = [], []
		for day in days:
			if getdate(day["date"]) in pending:
				document = pending[getdate(day["date"])]["document"]
				failed.append(
					{"name": str(day["date"]), "error": _("Waits for the approval of {0}").format(document)}
				)
				continue
			frappe.db.savepoint(SAVEPOINT)
			try:
				self.mark_day(getdate(day["date"]), day["status"])
				done.append(str(day["date"]))
			except Exception as e:
				frappe.db.rollback(save_point=SAVEPOINT)
				failed.append({"name": str(day["date"]), "error": frappe.utils.strip_html(str(e))})
		frappe.clear_messages()
		return {"done": done, "failed": failed}

	def mark_day(self, day, status: str, details: dict | None = None) -> str:
		"""A day marked Absent is cancelled and amended, so the record shows who changed it. `details`
		are further Attendance fields, such as the in and out time. Returns the attendance."""
		if status not in STATUSES:
			frappe.throw(_("Attendance can be marked {0}.").format(", ".join(STATUSES)))
		existing = frappe.db.get_value(
			"Attendance",
			{"employee": self.employee.name, "attendance_date": day, "docstatus": ["<", 2]},
			["name", "docstatus", "status"],
			as_dict=True,
		)
		if existing and existing.status == status and existing.docstatus == 1:
			return existing.name
		if existing and existing.docstatus == 0:
			doc = frappe.get_doc("Attendance", existing.name)
			doc.update({**(details or {}), "status": status})
			doc.save()
		elif existing:
			doc = amend(existing.name, status, details)
		else:
			doc = frappe.get_doc(
				{
					"doctype": "Attendance",
					"employee": self.employee.name,
					"company": self.employee.company,
					"attendance_date": day,
					**(details or {}),
					"status": status,
				}
			).insert()
		doc.submit()
		return doc.name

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

	def get_working_days(self, include_holidays: bool = False) -> list:
		"""Days up to today, within the employee's time with the company, without holidays unless asked."""
		holidays = set() if include_holidays else self.summary.get_holidays(self.employee.name)
		start = max(self.scope.from_date, getdate(self.employee.date_of_joining or self.scope.from_date))
		end = min(self.summary.until, getdate(self.employee.relieving_date or self.summary.until))
		return [day for day in days_between(start, end) if day not in holidays]


def amend(attendance: str, status: str, details: dict | None = None):
	"""Cancels a submitted attendance and inserts its amendment with the new status; the caller submits it."""
	old = frappe.get_doc("Attendance", attendance)
	old.cancel()
	doc = frappe.copy_doc(old)
	# copy_doc keeps the cancelled docstatus under tests; an amendment always starts as a draft
	doc.update({**(details or {}), "amended_from": old.name, "status": status, "docstatus": 0})
	return doc.insert()

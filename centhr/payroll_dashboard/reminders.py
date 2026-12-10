"""Reminders about what payroll waits for: unmarked attendance goes to the employee, an open leave
application or attendance request to whoever approves it."""

from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import flt, formatdate, get_url, getdate

from centhr.payroll_dashboard.attendance import AttendanceSummary, days_between
from centhr.payroll_dashboard.scope import Scope

LOG = "Payroll Reminder"
UNMARKED, LEAVE, REQUEST = "Unmarked Attendance", "Leave Application", "Attendance Request"
# Where CentHR opens each document, under its /centhr app path
PAGES = {LEAVE: "leave-applications", REQUEST: "attendance-requests"}


class Reminders:
	def __init__(self, scope: Scope):
		self.scope = scope
		self.period = (formatdate(scope.from_date), formatdate(scope.to_date))

	def send(self, employees: list[str] | None = None) -> dict:
		"""Send to the given employees, or to everyone in the cycle with something open. One email per
		employee about their own attendance, and one per approver about everything they have to decide.
		Also says who could not be reminded: employees without an email address, and employees whose
		requests have nobody to approve them."""
		frappe.has_permission("Attendance", "read", throw=True)
		rows = [
			frappe._dict(r) for r in self.scope.get_employees() if not employees or r["name"] in employees
		]
		self.no_email, self.no_approver = [], []
		reminded = self.remind_employees(rows) + self.remind_approvers(rows)
		return {
			"sent": len(reminded),
			"recipients": sorted(set(reminded)),
			"no_email": self.no_email,
			"no_approver": sorted(set(self.no_approver)),
		}

	def remind_employees(self, rows: list) -> list[str]:
		unmarked = self.get_unmarked_days(rows)
		emails = get_emails([row.name for row in rows])
		sent = []
		for row in rows:
			days = unmarked.get(row.name)
			if not days:
				continue
			email = emails.get(row.name)
			if not email:
				self.no_email.append(row.name)
				continue
			self.mail(
				email,
				row.employee_name,
				_("Action required: unmarked attendance for {0} to {1}").format(*self.period),
				_("Your attendance is not marked on these working days of the pay cycle:"),
				[],
				dates=[f"{_(day.strftime('%A'))}, {formatdate(day)}" for day in days],
			)
			self.log(row, UNMARKED, email)
			sent.append(email)
		return sent

	def get_unmarked_days(self, rows: list) -> dict[str, list]:
		"""Each employee's working days up to today without attendance and not waiting for an approver,
		as the audit counts them."""
		summary = AttendanceSummary(self.scope)
		names = [row.name for row in rows]
		marks, pending = summary.get_marks(names), summary.get_pending(names)
		days = {}
		for row in rows:
			holidays = summary.get_holidays(row.name)
			start = max(self.scope.from_date, getdate(row.date_of_joining or self.scope.from_date))
			end = min(summary.until, getdate(row.relieving_date or summary.until))
			taken = set(marks.get(row.name, {})) | set(pending.get(row.name, {})) | holidays
			days[row.name] = [day for day in days_between(start, end) if day not in taken]
		return days

	def remind_approvers(self, rows: list) -> list[str]:
		by_name = {row.name: row for row in rows}
		pending = defaultdict(list)
		for kind, document in self.get_open_documents(list(by_name)):
			approver = get_approver(document, by_name[document.employee])
			if approver:
				pending[approver].append((kind, document))
			else:
				self.no_approver.append(document.employee)

		emails = get_emails(list(by_name))
		for approver, documents in pending.items():
			employees = {document.employee for _kind, document in documents}
			# An email about one employee's requests goes to them too; one about several stays private
			only = next(iter(employees)) if len(employees) == 1 else None
			cc = [emails[only]] if only and emails.get(only) and emails[only] != approver else []
			self.mail(
				approver,
				frappe.db.get_value("User", approver, "full_name") or approver,
				_("Approvals waiting for payroll, {0} to {1}").format(*self.period),
				_("These requests of your team are still open. Please approve or reject them."),
				[self.describe(kind, document) for kind, document in documents],
				cc=cc,
				action=(_("Open leave applications"), get_url(f"/centhr/{PAGES[LEAVE]}?status=Open")),
			)
			for kind, document in documents:
				self.log(by_name[document.employee], kind, approver)
		return list(pending)

	def get_open_documents(self, employees: list[str]) -> list[tuple]:
		documents = []
		for kind, extra, fields in (
			(LEAVE, {"status": "Open"}, ["leave_approver", "leave_type", "total_leave_days"]),
			(REQUEST, {}, ["reason", "explanation"]),
		):
			rows = frappe.get_all(
				kind,
				filters={
					"employee": ["in", employees or [""]],
					"docstatus": 0,
					"from_date": ["<=", self.scope.to_date],
					"to_date": [">=", self.scope.from_date],
					**extra,
				},
				fields=["name", "employee", "employee_name", "from_date", "to_date", *fields],
			)
			documents += [(kind, row) for row in rows]
		return documents

	def describe(self, kind: str, document) -> dict:
		"""A line of the approver's email, linking to the document."""
		dates = _("{0} to {1}").format(formatdate(document.from_date), formatdate(document.to_date))
		if kind == LEAVE:
			what = _("{0}, {1} day(s)").format(_(document.leave_type), f"{flt(document.total_leave_days):g}")
		else:
			what = _("Attendance request ({0})").format(_(document.reason)) if document.reason else _(kind)
		return {
			"text": f"{document.employee_name}: {what}, {dates}",
			"document": document.name,
			"url": get_url(f"/centhr/{PAGES[kind]}/{document.name}"),
		}

	def mail(
		self,
		recipient: str,
		name: str,
		subject: str,
		intro: str,
		items: list,
		dates: list[str] | None = None,
		cc: list[str] | None = None,
		action: tuple[str, str] | None = None,
	) -> None:
		frappe.sendmail(
			recipients=[recipient],
			cc=cc or [],
			subject=subject,
			template="payroll_reminder",
			args={
				"recipient_name": name,
				"intro": intro,
				"items": items,
				"dates": dates or [],
				"action_label": action[0] if action else None,
				"action_url": action[1] if action else None,
				"from_date": self.period[0],
				"to_date": self.period[1],
			},
		)

	def log(self, employee, kind: str, recipient: str) -> None:
		frappe.get_doc(
			{
				"doctype": LOG,
				"employee": employee.name,
				"company": employee.company,
				"kind": kind,
				"recipient": recipient,
				"from_date": self.scope.from_date,
				"to_date": self.scope.to_date,
			}
		).insert(ignore_permissions=True)


def get_last_sent(employees: list[str], scope: Scope) -> dict:
	"""When each employee's last reminder of the cycle went out."""
	if not employees:
		return {}
	rows = frappe.get_all(
		LOG,
		filters={"employee": ["in", employees], "from_date": scope.from_date, "to_date": scope.to_date},
		fields=["employee", {"MAX": "creation", "as": "sent_on"}],
		group_by="employee",
	)
	return {row.employee: row.sent_on for row in rows}


def get_approver(document, employee) -> str | None:
	"""The document's own approver, else the employee's line manager, else the department's first
	approver who is not the employee. Nobody approves their own request, so the employee's own user
	is passed over at each step."""
	own = frappe.db.get_value("Employee", employee.name, ["user_id", "reports_to"], as_dict=True) or {}
	if document.get("leave_approver") and document.leave_approver != own.get("user_id"):
		return document.leave_approver
	user = own.get("reports_to") and frappe.db.get_value("Employee", own.reports_to, "user_id")
	if user and user != own.get("user_id"):
		return user
	if not employee.department:
		return None
	approvers = frappe.get_all(
		"Department Approver",
		filters={"parent": employee.department, "parentfield": "leave_approvers"},
		pluck="approver",
		order_by="idx asc",
	)
	return next((approver for approver in approvers if approver != own.get("user_id")), None)


def get_emails(employees: list[str]) -> dict[str, str]:
	rows = frappe.get_all(
		"Employee",
		filters={"name": ["in", employees or [""]]},
		fields=["name", "user_id", "company_email", "personal_email"],
	)
	return {row.name: row.user_id or row.company_email or row.personal_email for row in rows}

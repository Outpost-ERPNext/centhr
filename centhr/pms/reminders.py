"""The monthly KPI calendar: who still has open KPI Templates, and when the month closes.

Day 2 to 5 of the month: first reminder, the templates are due on the 5th.
Day 6 to the last day, which is the company's KPI Freeze Day or else the 15th: final reminder.
The day after: the freeze notice.
"""

import frappe
from frappe import _
from frappe.utils import add_months, escape_html, getdate, today

from centhr.pms import notifications
from centhr.pms.kpi import TEMPLATE
from centhr.pms.notice import Notice, Person, get_hr, get_hrbps, is_enabled, make_table
from centhr.pms.period import QUARTERS, KpiMonth
from centhr.pms.review import get_employees_with_kpi_result

DUE_DAY = 5
LAST_DAY = 15
FIRST, FINAL, FREEZE = "first_reminder", "final_reminder", "freeze_notice"


def send_todays_notices() -> None:
	"""Scheduled daily, for every company that has PMS Settings."""
	for company in frappe.get_all("PMS Settings", pluck="company"):
		try:
			calendar = KpiCalendar(company)
			notice = calendar.notice_of(getdate(today()).day)
			if notice:
				calendar.send(notice)
			frappe.db.commit()
		except Exception:
			# One company without a fiscal year must not stop the others
			frappe.db.rollback()
			frappe.log_error(title=f"KPI reminders of {company} were not sent")


class KpiCalendar:
	def __init__(self, company: str):
		self.company = company
		freeze_day = frappe.db.get_value("PMS Settings", company, "kpi_freeze_day")
		# Every month has a 27th and a day after it
		self.last_day = min(freeze_day or LAST_DAY, 27)
		self.freezes = bool(freeze_day)

	def notice_of(self, day: int) -> str | None:
		if 2 <= day <= min(DUE_DAY, self.last_day):
			return FIRST
		if 2 <= day <= self.last_day:
			return FINAL
		return FREEZE if day == self.last_day + 1 else None

	def send(self, notice: str) -> int:
		"""Returns how many people were told."""
		if not is_enabled(self.company):
			return 0
		return self.send_freeze_notice() if notice == FREEZE else self.send_reminders(notice == FINAL)

	def send_reminders(self, final: bool) -> int:
		"""Each line manager gets the open templates of their own team and each HRBP those of their
		channel. HR gets all of them."""
		templates = self.get_open_templates()
		if not templates:
			return 0
		sent = 0
		for person, rows in self.group_by_person(templates).items():
			sent += self.make_reminder(rows, final).send([person])
		return sent

	def get_open_templates(self) -> list:
		"""Drafts of this month, and of last month: the scheduler prepares a month's drafts on its 27th,
		so most of them are still open when the next month starts."""
		now = getdate(today())
		months = [KpiMonth.of(day, self.company) for day in (add_months(now, -1), now)]
		return [
			row
			for month in months
			for row in frappe.get_all(
				TEMPLATE,
				filters={
					"company": self.company,
					"fiscal_year": month.fiscal_year,
					"month": month.month,
					"docstatus": 0,
				},
				fields=["name", "employee", "employee_name", "department", "month", "fiscal_year"],
				order_by="employee_name asc",
			)
		]

	def group_by_person(self, templates: list) -> dict[Person, list]:
		groups = {person: list(templates) for person in get_hr(self.company)}
		for template in templates:
			manager = frappe.db.get_value("Employee", template.employee, "reports_to")
			others = {*notifications.people(manager), *get_hrbps(self.company, template.employee)}
			for person in others:
				rows = groups.setdefault(person, [])
				if template not in rows:
					rows.append(template)
		return groups

	def make_reminder(self, templates: list, final: bool) -> Notice:
		if final:
			subject = _("Final reminder: KPI Templates still open: {0}").format(len(templates))
			text = _("They were due on day {0} of the month. Submit them by day {1}.").format(
				DUE_DAY, self.last_day
			)
		else:
			subject = _("KPI Templates still open: {0}").format(len(templates))
			text = _("Submit them by day {0} of the month.").format(min(DUE_DAY, self.last_day))
		rows = [(t.employee_name, t.department, f"{t.month} {t.fiscal_year}") for t in templates]
		table = make_table([_("Employee"), _("Department"), _("Month")], rows)
		return Notice(self.company, subject, text + table, "pms/kpi-templates")

	def send_freeze_notice(self) -> int:
		month = KpiMonth.of(add_months(getdate(today()), -1), self.company)
		if self.freezes:
			text = _("The KPI Templates of {0} and earlier can no longer be changed.").format(month.label)
		else:
			text = _("The time to submit KPI Templates is over.")
		return Notice(
			self.company,
			_("KPIs of {0} are closed").format(self.company),
			escape_html(text),
			"pms/kpi-templates",
		).send([*get_hr(self.company, ("HR Manager", "HR User")), *self.get_line_managers()])

	def get_line_managers(self) -> list[Person]:
		managers = frappe.get_all(
			"Employee",
			filters={"company": self.company, "status": "Active", "reports_to": ["is", "set"]},
			pluck="reports_to",
			distinct=True,
		)
		return notifications.people(*managers)


class QuarterNotices:
	"""What HR can have sent before the 360 review of a quarter, from the PMS Settings page."""

	def __init__(self, company: str, fiscal_year: str, quarter: str):
		if quarter not in QUARTERS:
			frappe.throw(_("Choose a quarter."))
		self.company, self.fiscal_year, self.quarter = company, fiscal_year, quarter
		self.staff = frappe.get_all(
			"Employee",
			filters={"company": company, "status": "Active"},
			fields=["name", "employee_name", "department"],
			order_by="employee_name asc",
		)
		self.scored = get_employees_with_kpi_result([e.name for e in self.staff], fiscal_year, quarter)

	def send_kpi_missing(self) -> int:
		missing = [
			{"employee": e.name, "employee_name": e.employee_name, "reason": _("No submitted KPI Result")}
			for e in self.staff
			if e.name not in self.scored
		]
		if not missing:
			return 0
		return notifications.employees_skipped(
			self.company, self.fiscal_year, self.quarter, missing, get_hr(self.company)
		)

	def send_forms_ready(self) -> int:
		"""The departments where everyone has a KPI Result, so their PMS Form can be created."""
		waiting = {e.department for e in self.staff if e.name not in self.scored}
		ready = sorted({e.department for e in self.staff if e.department} - waiting)
		if not ready:
			return 0
		return Notice(
			self.company,
			_("{0}: departments ready for the {1} {2} review: {3}").format(
				self.company, self.quarter, self.fiscal_year, len(ready)
			),
			make_table([_("Department")], [(department,) for department in ready]),
			"pms/create-form",
		).send(get_hr(self.company))

"""Payroll settings of one company: its pay cycle and whether payroll recovers overdue advances."""

from datetime import date

import frappe
from frappe import _
from frappe.utils import add_days, add_months, cint, getdate, today

from centhr.payroll_dashboard import permissions

MAX_START_DAY = 28
YEARS_SHOWN = 6
MANAGER_ROLES = {"HR Manager", "System Manager"}
# HRMS's Payroll Settings that decide how every company's salary slips are worked out and booked
SITE_SETTINGS = (
	"payroll_based_on",
	"include_holidays_in_total_working_days",
	"consider_unmarked_attendance_as",
	"process_payroll_accounting_entry_based_on_employee",
)


def get_settings(company: str) -> dict:
	frappe.has_permission("Company", "read", doc=company, throw=True)
	start_day, auto_recover = frappe.db.get_value(
		"Company", company, ["payroll_cycle_start_day", "auto_recover_advances"]
	)
	return {
		"company": company,
		"start_day": cint(start_day) or 1,
		"auto_recover_advances": cint(auto_recover),
		"recovery_component": frappe.db.get_single_value("CentHr Settings", "iou_salary_component"),
		"can_edit": can_edit(),
		# CentHR runs monthly pay cycles only
		"frequency": "Monthly",
		"site": get_site_settings(),
		# Roles that may submit salary slips; none means the standard Salary Slip permissions decide
		"submitter_roles": permissions.get_submitter_roles(),
		"can_edit_submitter_roles": bool(frappe.has_permission(permissions.SETTINGS, "write")),
		"cost_center": get_payroll_cost_center(company),
	}


def can_edit() -> bool:
	"""HR and System Managers, and any role given write access to HRMS's Payroll Settings."""
	return bool(MANAGER_ROLES.intersection(frappe.get_roles())) or bool(
		frappe.has_permission("Payroll Settings", "write")
	)


def get_defaults() -> dict:
	"""What the dashboard opens on: the user's default company, or the only one they may read."""
	company = frappe.defaults.get_user_default("Company")
	if not (company and frappe.has_permission("Company", "read", doc=company)):
		companies = frappe.get_list("Company", pluck="name", limit_page_length=2)
		company = companies[0] if len(companies) == 1 else None
	return {"company": company, "can_submit_slips": permissions.can_submit_slips()}


def get_site_settings() -> dict:
	"""The calculation rules of HRMS's Payroll Settings; they apply to every company of the site."""
	settings = frappe.get_cached_doc("Payroll Settings")
	return {field: settings.get(field) for field in SITE_SETTINGS}


def save_site_settings(values: dict) -> None:
	"""Saved through the document, so HRMS checks the values and the user's right to change them."""
	settings = frappe.get_doc("Payroll Settings")
	settings.update({field: values[field] for field in SITE_SETTINGS if field in values})
	settings.save()


def save_settings(
	company: str,
	start_day: int,
	auto_recover_advances: bool,
	site: dict | None = None,
	submitter_roles: list[str] | None = None,
	cost_center: str | None = None,
) -> dict:
	if not can_edit():
		frappe.throw(_("You do not have permission to change the payroll settings."), frappe.PermissionError)
	frappe.has_permission("Company", "read", doc=company, throw=True)
	start_day = cint(start_day) or 1
	if not 1 <= start_day <= MAX_START_DAY:
		frappe.throw(_("The cycle start day must be between 1 and {0}.").format(MAX_START_DAY))
	if auto_recover_advances and not frappe.db.get_single_value("CentHr Settings", "iou_salary_component"):
		frappe.throw(
			_("Set the IOU Recovery Salary Component in CentHr Settings before turning on advance recovery."),
			title=_("Recovery Component Missing"),
		)
	# HR runs payroll without rights on the Company record itself
	frappe.db.set_value(
		"Company",
		company,
		{"payroll_cycle_start_day": start_day, "auto_recover_advances": cint(auto_recover_advances)},
	)
	if site:
		save_site_settings(site)
	if submitter_roles is not None and set(submitter_roles) != set(permissions.get_submitter_roles()):
		permissions.save_submitter_roles(submitter_roles)
	if cost_center and cost_center != get_payroll_cost_center(company):
		set_payroll_cost_center(company, cost_center)
	return get_settings(company)


def get_payroll_accounts(company: str) -> frappe._dict:
	"""What the company's payroll is booked to (CentHr Settings > Payroll); empty without a row for it."""
	return (
		frappe.db.get_value(
			"Payroll Cost Center Default",
			{"parenttype": permissions.SETTINGS, "parent": permissions.SETTINGS, "company": company},
			["channel", "cost_center", "payment_account", "payroll_payable_account"],
			as_dict=True,
		)
		or frappe._dict()
	)


def get_payroll_cost_center(company: str) -> str | None:
	return get_payroll_accounts(company).cost_center


def set_payroll_cost_center(company: str, cost_center: str) -> None:
	"""HR keeps the mapping from the dashboard without rights on CentHr Settings, as with the pay cycle."""
	if not can_edit():
		frappe.throw(_("You do not have permission to change the payroll settings."), frappe.PermissionError)
	settings = frappe.get_doc(permissions.SETTINGS)
	row = next((row for row in settings.payroll_cost_centers if row.company == company), None)
	if row:
		row.cost_center = cost_center
	else:
		settings.append("payroll_cost_centers", {"company": company, "cost_center": cost_center})
	settings.save(ignore_permissions=True)


def get_start_day(company: str | None) -> int:
	"""The company's cycle start day, 0 when it follows calendar months or its Payroll Period."""
	if not company:
		return 0
	day = cint(frappe.db.get_value("Company", company, "payroll_cycle_start_day"))
	return day if 1 < day <= MAX_START_DAY else 0


def get_cycle(start_day: int, day: date | str) -> tuple[date, date]:
	"""The pay cycle that contains `day`: from `start_day` of one month to the day before it in the next."""
	day = getdate(day)
	start = day.replace(day=start_day)
	if day.day < start_day:
		start = getdate(add_months(start, -1))
	return start, getdate(add_days(add_months(start, 1), -1))


def get_years(start_day: int) -> list[dict]:
	"""Payroll years, newest first. A cycle belongs to the month it ends in, so with start day 20 the
	year 2026 runs from 20 Dec 2025 to 19 Dec 2026."""
	current = getdate(today()).year
	years = []
	for year in range(current + 1, current + 1 - YEARS_SHOWN, -1):
		periods = [get_cycle(start_day, date(year, month, 1)) for month in range(1, 13)]
		years.append(
			{
				"label": str(year),
				"payroll_period": None,
				# Tells the page where these cycles come from, so it can say so
				"start_day": start_day,
				"from_date": periods[0][0],
				"to_date": periods[-1][1],
				"periods": [{"from_date": start, "to_date": end} for start, end in periods],
			}
		)
	return years

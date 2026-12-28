"""Whitelisted methods of the Payroll Dashboard. Every tab takes the same company and pay cycle."""

import frappe

from centhr.api.salary_overview import SalaryOverview
from centhr.payroll_dashboard import (
	advances,
	analytics,
	attendance,
	audit,
	auto_attendance,
	checkin_sync,
	compliance,
	gl_reco,
	mark_attendance,
	master_sheet,
	payment_request,
	processing,
	reconcile,
	reminders,
	reports,
	salary_breakdown,
	settings,
	structures,
	untracked_obligations,
)
from centhr.payroll_dashboard.scope import Scope


@frappe.whitelist()
def get_audit(from_date: str, to_date: str, company: str | None = None) -> dict:
	return audit.PayrollAudit(Scope.make(from_date, to_date, company)).run()


@frappe.whitelist(methods=["POST"])
def set_payroll_hold(
	employee: str, from_date: str, to_date: str, reason: str | None = None, cycles: int = 1
) -> dict:
	"""Hold the employee's salary from this cycle on: for `cycles` cycles, or until released when 0.
	A draft salary slip of the cycle is saved again, so it is marked Withheld (`slips`); one that could
	not be saved is in `failed`."""
	scope = Scope.make(from_date, to_date)
	name = audit.set_hold(employee, scope, reason, cycles)
	slips = audit.update_draft_slips(employee, scope.from_date, scope.to_date)
	return {"name": name, "slips": slips["done"], "failed": slips["failed"]}


@frappe.whitelist(methods=["POST"])
def set_payroll_holds(
	employees: list[str] | str, from_date: str, to_date: str, reason: str | None = None, cycles: int = 1
) -> dict:
	"""Hold several salaries for the same reason; employees already on hold are skipped."""
	return audit.set_holds(parse(employees), Scope.make(from_date, to_date), reason, cycles)


@frappe.whitelist(methods=["POST"])
def release_payroll_hold(withholding: str) -> dict:
	"""Release the hold; its draft salary slips are saved again, so they are no longer withheld."""
	slips = audit.release_hold(withholding)
	return {"slips": slips["done"], "failed": slips["failed"]}


@frappe.whitelist(methods=["POST"])
def release_payroll_holds(withholdings: list[str] | str) -> dict:
	return audit.release_holds(parse(withholdings))


@frappe.whitelist()
def get_attendance(from_date: str, to_date: str, company: str | None = None) -> list[dict]:
	frappe.has_permission("Attendance", "read", throw=True)
	return attendance.get_rows(Scope.make(from_date, to_date, company))


@frappe.whitelist()
def get_attendance_register(
	from_date: str, to_date: str, company: str | None = None, department: str | None = None
) -> dict:
	"""The cycle as a day grid: each employee's code per date, with totals."""
	frappe.has_permission("Attendance", "read", throw=True)
	return attendance.get_register(Scope.make(from_date, to_date, company), department)


@frappe.whitelist(methods=["POST"])
def export_attendance(
	from_date: str,
	to_date: str,
	company: str | None = None,
	view: str = "summary",
	employees: list[str] | str | None = None,
):
	"""The Attendance tab as an Excel file: the summary or the register; `employees` keeps the rows and
	order the page shows."""
	frappe.has_permission("Attendance", "read", throw=True)
	attendance.export(Scope.make(from_date, to_date, company), view, parse(employees))


@frappe.whitelist()
def get_checkin_mismatch(from_date: str, to_date: str, company: str | None = None) -> dict:
	"""Employees whose check-ins of the cycle did not become attendance, for the Processing tab's warning."""
	if not frappe.has_permission("Attendance", "read"):
		return {"employees": 0, "days": 0, "names": []}
	return attendance.get_checkin_mismatch(Scope.make(from_date, to_date, company))


@frappe.whitelist()
def get_processing(from_date: str, to_date: str, company: str | None = None) -> dict:
	return processing.get_processing(Scope.make(from_date, to_date, company))


@frappe.whitelist(methods=["POST"])
def update_salary_slips(action: str, names: list[str] | str) -> dict:
	return processing.update_slips(action, parse(names))


@frappe.whitelist(methods=["POST"])
def export_salary_slips(
	from_date: str, to_date: str, company: str | None = None, slips: list[str] | str | None = None
):
	"""The cycle's salary slips as an Excel payroll sheet; `slips` keeps the rows and order the page shows."""
	processing.export_slips(Scope.make(from_date, to_date, company), parse(slips))


@frappe.whitelist(methods=["POST"])
def recalculate_draft_salary_slips(from_date: str, to_date: str, company: str | None = None) -> dict:
	"""Work out every draft salary slip of the cycle again; many are done in a background job."""
	return processing.recalculate_drafts(Scope.make(from_date, to_date, company))


@frappe.whitelist(methods=["POST"])
def export_salary_register(
	from_date: str, to_date: str, company: str | None = None, slips: list[str] | str | None = None
):
	"""The cycle's salary slips with a column per earning and deduction; `slips` keeps the rows and order
	the page shows."""
	processing.export_salary_register(Scope.make(from_date, to_date, company), parse(slips))


@frappe.whitelist(methods=["POST"])
def delete_negative_salary_slips(from_date: str, to_date: str, company: str | None = None) -> dict:
	"""Delete the cycle's draft salary slips whose net pay is below zero."""
	return processing.delete_negative_slips(Scope.make(from_date, to_date, company))


@frappe.whitelist()
def get_payout_list(payroll_entry: str) -> dict:
	"""Who a payroll entry pays, with their bank details."""
	return processing.get_payout_list(payroll_entry)


@frappe.whitelist()
def export_payout_list(payroll_entry: str):
	processing.export_payout_list(payroll_entry)


@frappe.whitelist(methods=["POST"])
def decide_payment_request(name: str, approve: bool | int, reason: str | None = None) -> dict:
	"""Approve or reject a Payment Request Form. Only Accounts may."""
	return payment_request.decide(name, bool(frappe.utils.cint(approve)), reason)


@frappe.whitelist(methods=["POST"])
def mark_auto_attendance(from_date: str, to_date: str, company: str | None = None) -> dict:
	"""Mark Present on the unmarked working days of employees whose salary structure asks for it."""
	return auto_attendance.mark(Scope.make(from_date, to_date, company))


@frappe.whitelist()
def get_attendance_days(
	employee: str, from_date: str, to_date: str, include_holidays: bool | int = False
) -> list[dict]:
	"""The employee's working days of the cycle without attendance or marked Absent, and with
	`include_holidays` their holidays without attendance. A day that waits for an approver says so."""
	frappe.has_permission("Attendance", "read", throw=True)
	correction = mark_attendance.AttendanceCorrection(employee, Scope.make(from_date, to_date))
	return correction.get_days(bool(frappe.utils.cint(include_holidays)))


@frappe.whitelist()
def get_attendance_breakdown(employee: str, from_date: str, to_date: str) -> list[dict]:
	"""The employee's days of the cycle up to today that are not plainly worked, each with its kind."""
	frappe.has_permission("Attendance", "read", throw=True)
	return mark_attendance.AttendanceCorrection(employee, Scope.make(from_date, to_date)).get_breakdown()


@frappe.whitelist(methods=["POST"])
def sync_checkin_attendance(
	from_date: str, to_date: str, company: str | None = None, employees: list[str] | str | None = None
) -> dict:
	"""Mark Present, with in and out time, the working days employees checked in on without attendance
	or marked Absent. Without `employees`, everyone in the cycle."""
	return checkin_sync.sync(Scope.make(from_date, to_date, company), parse(employees))


@frappe.whitelist()
def get_assignable_structures(company: str | None = None) -> list[dict]:
	"""Active salary structures the user may assign."""
	return structures.get_assignable_structures(company)


@frappe.whitelist(methods=["POST"])
def assign_salary_structure(employee: str, salary_structure: str, from_date: str, base: float) -> str:
	"""A new salary structure assignment of the employee from `from_date`; earlier ones are kept."""
	return structures.assign(employee, salary_structure, from_date, base)


@frappe.whitelist(methods=["POST"])
def revise_salary_structures(
	employees: list[str] | str,
	from_date: str,
	salary_structure: str | None = None,
	base_mode: str = "keep",
	value: float = 0,
) -> dict:
	"""A new assignment per employee: another structure, a changed base (keep, percent, flat, fixed), or both."""
	return structures.revise(parse(employees), from_date, salary_structure or None, base_mode, value)


@frappe.whitelist(methods=["POST"])
def mark_employee_attendance(employee: str, from_date: str, to_date: str, days: list[dict] | str) -> dict:
	"""Mark each of `days` ({date, status}); a day marked Absent is amended to the new status."""
	return mark_attendance.AttendanceCorrection(employee, Scope.make(from_date, to_date)).mark(parse(days))


@frappe.whitelist(methods=["POST"])
def send_payroll_reminders(
	from_date: str, to_date: str, company: str | None = None, employees: list[str] | str | None = None
) -> dict:
	"""Remind employees of unmarked attendance and approvers of open leave and attendance requests."""
	return reminders.Reminders(Scope.make(from_date, to_date, company)).send(parse(employees))


@frappe.whitelist()
def get_analytics(
	view: str, from_date: str, to_date: str, company: str | None = None, cycles: int = analytics.MONTHS_COMPARED
) -> dict:
	"""`cycles` is how many pay cycles the multi-month view compares, up to 24."""
	return analytics.get_analytics(Scope.make(from_date, to_date, company), view, frappe.utils.cint(cycles))


@frappe.whitelist()
def get_salary_breakdown(
	from_date: str,
	to_date: str,
	company: str | None = None,
	department: str | None = None,
	employee: str | None = None,
) -> dict:
	"""CTC, gross, deductions and net pay month by month, by department and employee, for any dates.
	`department` takes in the departments under it; `employee` is an ID or part of a name."""
	frappe.has_permission("Salary Slip", "read", throw=True)
	return salary_breakdown.SalaryBreakdown(from_date, to_date, company, department, employee).run()


@frappe.whitelist(methods=["POST"])
def export_salary_breakdown(
	from_date: str,
	to_date: str,
	company: str | None = None,
	department: str | None = None,
	employee: str | None = None,
	grouping: str = "dept_employee",
):
	"""The breakdown as an Excel salary register, grouped by department and employee, department or employee."""
	salary_breakdown.SalaryBreakdown(from_date, to_date, company, department, employee).export(grouping)


@frappe.whitelist(methods=["POST"])
def export_gl_reco(
	view: str,
	from_date: str,
	to_date: str,
	company: str | None = None,
	status: str | None = None,
	search: str | None = None,
):
	"""One view of the Salary Register vs GL reco (account, journal or employee) as an Excel file,
	with the rows of `status` that hold the `search` text, as the page shows them."""
	gl_reco.export(Scope.make(from_date, to_date, company), view, status, search)


@frappe.whitelist()
def get_advances(from_date: str, to_date: str, company: str | None = None) -> dict:
	return advances.get_advances(Scope.make(from_date, to_date, company))


@frappe.whitelist(methods=["POST"])
def recover_advance(advance: str, salary_component: str, payroll_date: str, amount: float | None = None) -> str:
	"""Deduct the advance in the cycle of `payroll_date`: all that is unrecovered, or `amount` of it."""
	return advances.recover_advance(advance, salary_component, payroll_date, amount)


@frappe.whitelist(methods=["POST"])
def add_deduction(
	employee: str,
	salary_component: str,
	amount: float,
	payroll_date: str | None = None,
	from_date: str | None = None,
	to_date: str | None = None,
) -> str:
	"""A salary deduction: once on `payroll_date`, or every cycle from `from_date` to `to_date`."""
	return advances.add_deduction(employee, salary_component, amount, payroll_date, from_date, to_date)


@frappe.whitelist()
def get_tab_counts(from_date: str, to_date: str, company: str | None = None) -> dict:
	"""What the tab badges count: advances still to recover, and obligations past or near their deadline."""
	scope = Scope.make(from_date, to_date, company)
	return {
		"advances": len(advances.get_pending_advances(scope)),
		**compliance.get_urgency(scope),
		# While a payroll entry is queued the dashboard polls, whatever tab is open
		"queued_runs": count_queued_runs(scope),
	}


def count_queued_runs(scope: Scope) -> int:
	"""The cycle's payroll entries that HRMS is still creating or submitting slips for in the background."""
	if not frappe.has_permission("Payroll Entry", "read"):
		return 0
	return len(
		frappe.get_list(
			"Payroll Entry",
			filters={
				**scope.company_filter,
				"status": "Queued",
				"start_date": ["<=", scope.to_date],
				"end_date": [">=", scope.from_date],
			},
			pluck="name",
			limit_page_length=0,
		)
	)


@frappe.whitelist()
def get_audit_issue_count(from_date: str, to_date: str, company: str | None = None) -> int:
	"""How many checks of the Pre-Check Audit found something, for the tab badge before the tab is opened.
	The employee count and the holds are not checks."""
	cards = audit.PayrollAudit(Scope.make(from_date, to_date, company)).run()["cards"]
	return sum(1 for card in cards if not card.get("info") and card["key"] != "hold" and card["count"])


@frappe.whitelist()
def get_dashboard_defaults() -> dict:
	"""What the dashboard opens on and what the user may do: the default company and `can_submit_slips`."""
	return settings.get_defaults()


@frappe.whitelist()
def get_reports() -> list[dict]:
	return reports.get_reports()


@frappe.whitelist()
def get_compliance(from_date: str, to_date: str, company: str | None = None) -> dict:
	return compliance.get_compliance(Scope.make(from_date, to_date, company))


@frappe.whitelist(methods=["POST"])
def set_up_obligations(from_date: str, to_date: str, company: str, accounts: list[str] | str) -> list[str]:
	"""Create the suggested obligation for liability accounts that payroll books to and none tracks."""
	return untracked_obligations.set_up(Scope.make(from_date, to_date, company), parse(accounts))


@frappe.whitelist(methods=["POST"])
def request_obligation_payment(
	obligation: str,
	amount: float,
	payment_account: str | None = None,
	reference: str | None = None,
	from_date: str | None = None,
	to_date: str | None = None,
	purpose: str | None = None,
	employees: list[str] | str | None = None,
	include_unallocated: bool | int = False,
) -> str:
	"""`reference` is the challan or remittance number; the dates are the period the amount accrued in.
	`employees` lists those whose share of the period the request remits; with `include_unallocated`
	it also remits what was booked without a salary slip."""
	period = Scope.make(from_date, to_date) if from_date and to_date else None
	return compliance.request_payment(
		obligation,
		amount,
		payment_account,
		reference,
		period,
		purpose,
		parse(employees),
		bool(frappe.utils.cint(include_unallocated)),
	)


@frappe.whitelist()
def get_obligation_breakdown(obligation: str, from_date: str, to_date: str) -> dict:
	"""The employees and salary components an obligation's liability of the cycle comes from."""
	return compliance.ObligationBreakdown(obligation, Scope.make(from_date, to_date)).run()


@frappe.whitelist()
def export_obligation_breakdown(obligation: str, from_date: str, to_date: str):
	compliance.ObligationBreakdown(obligation, Scope.make(from_date, to_date)).export()


# Settings of the chosen company


@frappe.whitelist()
def get_payroll_settings(company: str) -> dict:
	return settings.get_settings(company)


@frappe.whitelist()
def get_payroll_cost_center(company: str) -> dict:
	"""The cost centre the company's payroll is booked to, asked for at Generate when there is none."""
	frappe.has_permission("Company", "read", doc=company, throw=True)
	return {"cost_center": settings.get_payroll_cost_center(company), "can_edit": settings.can_edit()}


@frappe.whitelist(methods=["POST"])
def set_payroll_cost_center(company: str, cost_center: str) -> None:
	from centhr.centhr.doctype.centhr_settings.centhr_settings import validate_payroll_cost_center

	validate_payroll_cost_center(company, cost_center)
	settings.set_payroll_cost_center(company, cost_center)


@frappe.whitelist(methods=["POST"])
def save_payroll_settings(
	company: str,
	start_day: int,
	auto_recover_advances: bool | int = False,
	site: dict | str | None = None,
	submitter_roles: list[str] | str | None = None,
	cost_center: str | None = None,
) -> dict:
	"""The company's pay cycle start day and whether payroll recovers overdue advances. `site` holds
	the calculation rules of HRMS's Payroll Settings, which apply to every company; `submitter_roles`
	the roles that may submit salary slips (CentHr Settings), left as they are when not sent;
	`cost_center` the cost centre the company's payroll is booked to."""
	return settings.save_settings(
		company,
		start_day,
		bool(int(auto_recover_advances)),
		parse(site),
		parse(submitter_roles),
		cost_center or None,
	)


@frappe.whitelist(methods=["POST"])
def recover_overdue_advances(company: str, to_date: str) -> int:
	"""Schedule every overdue advance of the company for deduction in the cycle ending on `to_date`."""
	frappe.has_permission("Additional Salary", "create", throw=True)
	frappe.has_permission("Company", "read", doc=company, throw=True)
	return len(advances.recover_overdue_advances(company, to_date, force=True))


# Salary slip quick view and Excel reconciliation


@frappe.whitelist()
def get_salary_slip_details(name: str) -> dict:
	return processing.get_slip_details(name)


@frappe.whitelist()
def download_master_sheet_template(from_date: str, to_date: str, company: str | None = None):
	"""The Excel sheet Finance fills in for the reconciliation, with the cycle's employees listed."""
	frappe.has_permission("Salary Slip", "read", throw=True)
	master_sheet.download_template(Scope.make(from_date, to_date, company))


@frappe.whitelist()
def get_master_sheet_reconciliation(from_date: str, to_date: str, company: str | None = None) -> dict:
	"""How the cycle's master payroll sheet compares with its salary slips."""
	frappe.has_permission("Salary Slip", "read", throw=True)
	return reconcile.reconcile(Scope.make(from_date, to_date, company))


@frappe.whitelist(methods=["POST"])
def upload_master_sheet(from_date: str, to_date: str, company: str | None = None) -> dict:
	"""Keep the uploaded master payroll sheet (the request's `file`) for the cycle, in place of the one
	it had, and compare it with the cycle's salary slips."""
	frappe.has_permission("Salary Slip", "read", throw=True)
	upload = frappe.request.files.get("file")
	if not upload:
		frappe.throw(frappe._("Choose the master payroll sheet to upload."))
	scope = Scope.make(from_date, to_date, company)
	master_sheet.store(scope, upload.filename, upload.stream.read())
	return reconcile.reconcile(scope)


@frappe.whitelist(methods=["POST"])
def remove_master_sheet(from_date: str, to_date: str, company: str | None = None) -> None:
	frappe.has_permission(master_sheet.DOCTYPE, "delete", throw=True)
	master_sheet.remove(Scope.make(from_date, to_date, company))


@frappe.whitelist()
def export_master_sheet_reconciliation(
	from_date: str, to_date: str, company: str | None = None, status: str | None = None
):
	"""The reconciled rows as an Excel file: all of them, or those of one status."""
	frappe.has_permission("Salary Slip", "read", throw=True)
	reconcile.export(Scope.make(from_date, to_date, company), status)


@frappe.whitelist()
def get_master_sheet_columns(from_date: str, to_date: str, company: str | None = None) -> dict:
	"""For Map Columns: the sheet's headers and which of them holds each thing CentHR compares."""
	frappe.has_permission("Salary Slip", "read", throw=True)
	return get_column_mapping(Scope.make(from_date, to_date, company)).as_dict()


@frappe.whitelist(methods=["POST"])
def save_master_sheet_columns(from_date: str, to_date: str, company: str, mapping: dict | str) -> dict:
	"""Save the company's column mapping and compare the cycle's sheet again with it."""
	scope = Scope.make(from_date, to_date, company)
	get_column_mapping(scope).save(frappe.parse_json(mapping) if isinstance(mapping, str) else mapping)
	return reconcile.reconcile(scope)


def get_column_mapping(scope: Scope) -> master_sheet.ColumnMapping:
	stored = master_sheet.get_stored(scope)
	if not stored:
		frappe.throw(frappe._("Upload the master sheet of this cycle first."))
	return master_sheet.ColumnMapping(scope.company, master_sheet.read_stored(stored).headers)


@frappe.whitelist()
def get_advance_details(name: str, from_date: str | None = None, to_date: str | None = None) -> dict:
	"""With a pay cycle, also where the advance's recovery stands in it."""
	scope = Scope.make(from_date, to_date) if from_date and to_date else None
	return advances.get_advance_details(name, scope)


def parse(value):
	"""A list or dict argument arrives as JSON from a form post."""
	return frappe.parse_json(value) if isinstance(value, str) else value

"""Advances & Deductions tab: unrecovered employee advances and this cycle's deductions."""

import frappe
from frappe import _
from frappe.utils import flt, fmt_money
from hrms.hr.doctype.employee_advance.employee_advance import create_return_through_additional_salary

from centhr.iou.advance import outstanding
from centhr.payroll_dashboard.scope import Scope


def get_advances(scope: Scope) -> dict:
	return {
		"advances": get_pending_advances(scope),
		"deductions": get_cycle_deductions(scope),
		"auto_recovery": bool(
			scope.company and frappe.db.get_value("Company", scope.company, "auto_recover_advances")
		),
		# The component a deduction that recovers an advance is booked under, unless HR picks another
		"iou_component": frappe.db.get_single_value("CentHr Settings", "iou_salary_component"),
	}


def get_pending_advances(scope: Scope) -> list:
	"""Paid advances the employee has not settled by expense claim or return."""
	if not frappe.has_permission("Employee Advance", "read"):
		return []
	rows = frappe.get_list(
		"Employee Advance",
		filters={**scope.company_filter, "docstatus": 1, "paid_amount": [">", 0]},
		fields=[
			"name",
			"employee",
			"employee_name",
			"department",
			"posting_date",
			"purpose",
			"advance_amount",
			"paid_amount",
			"claimed_amount",
			"return_amount",
			"pending_amount",
			"repay_unclaimed_amount_from_salary",
			"due_date",
			"currency",
			"status",
		],
		order_by="posting_date asc",
		limit_page_length=0,
	)
	scheduled = get_scheduled_amounts([row.name for row in rows])
	# HRMS's pending_amount is what is still to be paid out, not what is still to be settled
	rows = [row for row in rows if outstanding(row) > 0]
	for row in rows:
		row.pending_amount = outstanding(row)
		# Settled by expense claims, returns and salary deductions so far
		row.recovered_amount = flt(row.claimed_amount) + flt(row.return_amount)
		row.overdue = is_due(row, scope.to_date)
		row.due_status = due_status(row, scope)
		row.scheduled_amount = scheduled.get(row.name, 0.0)
		row.recovery_scheduled = row.scheduled_amount > 0
		# What another deduction may still take
		row.recoverable_amount = max(flt(row.pending_amount - row.scheduled_amount, 2), 0.0)
	return rows


def get_scheduled_amounts(advances: list[str]) -> dict[str, float]:
	"""Advance -> what salary deductions that payroll has not taken yet will recover of it. A deduction on
	a submitted slip is done: it counts as a return on the advance, and what is left can be recovered
	again, such as in the next cycle."""
	deductions = frappe.get_all(
		"Additional Salary",
		filters={"ref_doctype": "Employee Advance", "ref_docname": ["in", advances or [""]], "docstatus": ["<", 2]},
		fields=["name", "ref_docname", "amount"],
	)
	add_salary_slips(deductions)
	amounts: dict[str, float] = {}
	for deduction in deductions:
		if not deduction.slip_submitted:
			amounts[deduction.ref_docname] = amounts.get(deduction.ref_docname, 0.0) + flt(deduction.amount)
	return amounts


DEDUCTION_FIELDS = [
	"name",
	"employee",
	"employee_name",
	"salary_component",
	"amount",
	"currency",
	"ref_doctype",
	"ref_docname",
	"payroll_date",
	"is_recurring",
	"from_date",
	"to_date",
]


def get_cycle_deductions(scope: Scope) -> list:
	"""The Additional Salary deductions payroll takes in the cycle: those dated in it, and the
	recurring ones whose period covers it."""
	if not frappe.has_permission("Additional Salary", "read"):
		return []
	common = {**scope.company_filter, "docstatus": 1, "type": "Deduction"}
	once = {**common, "is_recurring": 0, "payroll_date": ["between", [scope.from_date, scope.to_date]]}
	recurring = {
		**common,
		"is_recurring": 1,
		"disabled": 0,
		"from_date": ["<=", scope.to_date],
		"to_date": [">=", scope.from_date],
	}
	deductions = [
		row
		for filters in (once, recurring)
		for row in frappe.get_list(
			"Additional Salary", filters=filters, fields=DEDUCTION_FIELDS, limit_page_length=0
		)
	]
	for deduction in deductions:
		deduction.kind = deduction_kind(deduction)
	add_salary_slips(deductions, scope)
	return sorted(deductions, key=lambda d: (d.employee, d.name))


def deduction_kind(deduction) -> str:
	if deduction.ref_doctype == "Employee Advance":
		return "Advance recovery"
	return "Recurring" if deduction.is_recurring else "One-time"


def add_salary_slips(deductions: list, scope: Scope | None = None) -> None:
	"""`salary_slip` on each deduction: the slip that took it off the salary, once there is one, and
	`slip_submitted`, whether that slip is final.
	A recurring deduction is on a slip in every cycle, so with a `scope` only that cycle's slip counts."""
	lines = frappe.get_all(
		"Salary Detail",
		filters={
			"parenttype": "Salary Slip",
			"additional_salary": ["in", [d.name for d in deductions] or [""]],
			"docstatus": ["<", 2],
		},
		fields=["additional_salary", "parent", "docstatus"],
	)
	if scope and lines:
		in_cycle = set(
			frappe.get_all(
				"Salary Slip",
				filters={
					"name": ["in", [line.parent for line in lines]],
					**scope.ending_filter,
				},
				pluck="name",
			)
		)
		lines = [line for line in lines if line.parent in in_cycle]
	slip_of = {line.additional_salary: line for line in lines}
	for deduction in deductions:
		line = slip_of.get(deduction.name)
		deduction.salary_slip = line.parent if line else None
		deduction.slip_submitted = bool(line and line.docstatus == 1)


def add_deduction(
	employee: str,
	salary_component: str,
	amount: float,
	payroll_date: str | None = None,
	from_date: str | None = None,
	to_date: str | None = None,
) -> str:
	"""Deducts an amount from the employee's salary, as an Additional Salary: once in the cycle of
	`payroll_date`, or in every cycle from `from_date` to `to_date`. HRMS's own rules and the
	user's rights on Additional Salary decide whether it is allowed."""
	from hrms.payroll.doctype.salary_structure_assignment.salary_structure_assignment import (
		get_employee_currency,
	)

	if frappe.db.get_value("Salary Component", salary_component, "type") != "Deduction":
		frappe.throw(_("{0} is not a deduction component.").format(salary_component))
	recurring = bool(from_date or to_date)
	if recurring and not (from_date and to_date):
		frappe.throw(_("A recurring deduction needs the date it starts and the date it ends."))
	if not recurring and not payroll_date:
		frappe.throw(_("Choose the payroll date of the deduction."))
	if flt(amount) <= 0:
		frappe.throw(_("A deduction needs an amount above zero."))

	doc = frappe.get_doc(
		{
			"doctype": "Additional Salary",
			"employee": employee,
			"company": frappe.db.get_value("Employee", employee, "company"),
			"salary_component": salary_component,
			"amount": flt(amount),
			"currency": get_employee_currency(employee),
			"is_recurring": int(recurring),
			"payroll_date": None if recurring else payroll_date,
			"from_date": from_date if recurring else None,
			"to_date": to_date if recurring else None,
		}
	)
	doc.insert()
	doc.submit()
	return doc.name


def recover_advance(advance: str, salary_component: str, payroll_date: str, amount: float | None = None) -> str:
	"""Deducts the advance from the employee's salary, as the Employee Advance form does: all that is
	unrecovered and not scheduled yet, or `amount` of it. The deduction is linked to the advance, so it counts as a return."""
	doc = frappe.get_doc("Employee Advance", advance)
	doc.check_permission("read")
	if not doc.repay_unclaimed_amount_from_salary:
		frappe.throw(_("Tick Repay Unclaimed Amount from Salary on {0} to recover it through payroll.").format(advance))
	unrecovered = flt(outstanding(doc) - get_scheduled_amounts([advance]).get(advance, 0), 2)
	if unrecovered <= 0:
		frappe.throw(_("Everything that is unrecovered of {0} is settled or scheduled already.").format(advance))
	amount = unrecovered if amount is None else flt(amount)
	if amount <= 0 or amount > unrecovered:
		frappe.throw(
			_("Recover between 0 and {0}, the amount of {1} still unrecovered.").format(
				fmt_money(unrecovered, currency=doc.currency), advance
			)
		)
	return create_salary_recovery(doc, salary_component, payroll_date, amount)


def create_salary_recovery(doc, salary_component: str, payroll_date, amount: float, ignore_permissions: bool = False) -> str:
	"""Submits an Additional Salary deduction for the advance. The salary slip then reduces the net pay,
	and HRMS records the deduction as a return on the advance."""
	additional = create_return_through_additional_salary(doc)
	additional.update({"salary_component": salary_component, "payroll_date": payroll_date, "amount": amount})
	additional.flags.ignore_permissions = ignore_permissions
	additional.insert()
	additional.submit()
	return additional.name


def is_due(advance, cycle_end) -> bool:
	"""Due for recovery in a cycle: its due date, or its posting date when it has none, is on or
	before the cycle's end."""
	due = advance.get("due_date") or advance.get("posting_date")
	return bool(due) and frappe.utils.getdate(due) <= frappe.utils.getdate(cycle_end)


def recover_overdue_advances(company: str, cycle_end, force: bool = False) -> list[str]:
	"""Schedules every overdue advance of the company for deduction in the cycle that ends on
	`cycle_end`. Runs when payroll is generated for a company that recovers advances in payroll, or
	with `force` from the Advances tab. Advances with a claim still in approval are skipped, and so are
	those with a deduction payroll has not taken yet: HR may have lowered it on purpose. Returns the Additional Salary records created."""
	from centhr.iou import settings as iou_settings
	from centhr.iou.claim import claims_in_approval

	if not force and not frappe.db.get_value("Company", company, "auto_recover_advances"):
		return []

	advances = frappe.get_all(
		"Employee Advance",
		filters={"company": company, "docstatus": 1, "paid_amount": [">", 0]},
		fields=["name", "posting_date", "due_date", "paid_amount", "claimed_amount", "return_amount"],
	)
	due = [row for row in advances if outstanding(row) > 0 and is_due(row, cycle_end)]
	if not due:
		return []

	names = [row.name for row in due]
	skipped = set(claims_in_approval(names)) | set(get_scheduled_amounts(names))
	component = iou_settings.salary_component()
	return [
		create_salary_recovery(
			frappe.get_doc("Employee Advance", row.name), component, cycle_end, outstanding(row), ignore_permissions=True
		)
		for row in due
		if row.name not in skipped
	]


ADVANCE_FIELDS = [
	"name",
	"employee",
	"employee_name",
	"department",
	"company",
	"status",
	"docstatus",
	"posting_date",
	"due_date",
	"purpose",
	"purpose_type",
	"currency",
	"advance_amount",
	"paid_amount",
	"claimed_amount",
	"return_amount",
	"repay_unclaimed_amount_from_salary",
]


def get_advance_details(name: str, scope: Scope | None = None) -> dict:
	"""One employee advance for the quick view: its amounts, the expense claims that settled part of
	it, the salary deductions scheduled or made for it, and where its recovery stands in the cycle."""
	doc = frappe.get_doc("Employee Advance", name)
	doc.check_permission("read")
	deductions = frappe.get_all(
		"Additional Salary",
		filters={"ref_doctype": "Employee Advance", "ref_docname": name, "docstatus": ["<", 2]},
		fields=["name", "salary_component", "amount", "payroll_date", "docstatus"],
		order_by="payroll_date asc",
	)
	add_salary_slips(deductions)
	claims = frappe.get_all(
		"Expense Claim Advance",
		filters={"employee_advance": name, "parenttype": "Expense Claim", "docstatus": ["<", 2]},
		fields=["parent", "allocated_amount", "docstatus"],
	)
	scheduled = flt(sum(flt(d.amount) for d in deductions if not d.slip_submitted), 2)
	return {
		**{field: doc.get(field) for field in ADVANCE_FIELDS},
		"outstanding_amount": outstanding(doc),
		"recovery_scheduled": scheduled > 0,
		"recoverable_amount": max(flt(outstanding(doc) - scheduled, 2), 0.0),
		"deductions": deductions,
		"claims": claims,
		"due_status": due_status(doc, scope),
		"recovery_note": recovery_note(doc, deductions, scope),
	}


def due_status(advance, scope: Scope | None) -> str:
	"""Where the advance's due date falls against the pay cycle."""
	if not advance.get("due_date"):
		return "No due date"
	due = frappe.utils.getdate(advance.due_date)
	if not scope:
		return "Overdue" if due < frappe.utils.getdate() else "Upcoming"
	if due < scope.from_date:
		return "Overdue"
	return "Due this cycle" if due <= scope.to_date else "Upcoming"


def recovery_note(advance, deductions: list, scope: Scope | None) -> str:
	"""Why the advance is, or is not, taken off a salary in the cycle."""
	from centhr.iou.claim import claims_in_approval

	if outstanding(advance) <= 0:
		return _("Settled in full; nothing is left to recover.")
	waiting = [d for d in deductions if not d.get("slip_submitted")]
	if waiting:
		latest = waiting[-1]
		if latest.salary_slip:
			return _("Deducted on salary slip {0}.").format(latest.salary_slip)
		return _("A deduction is scheduled for {0}.").format(frappe.format(latest.payroll_date, "Date"))
	if not advance.repay_unclaimed_amount_from_salary:
		return _("Not recovered through payroll: Repay Unclaimed Amount from Salary is not ticked.")
	if claims_in_approval([advance.name]):
		return _("An expense claim against it is still in approval, so payroll leaves it alone.")
	if scope and not is_due(advance, scope.to_date):
		return _("Not due in this cycle yet.")
	return _("Due and not scheduled yet. Use Recover in payroll, or it is scheduled when payroll is generated.")

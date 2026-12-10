"""Salary structure changes from the Payroll Dashboard: assign or change one employee's structure and
base, or revise several at once (a new structure, a raise). Each change is a new Salary Structure
Assignment from a date. Earlier assignments are kept: HRMS pays by the latest one that applies, so the
history of the employee's pay stays as it was."""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from centhr.payroll_dashboard import confidential

ASSIGNMENT = "Salary Structure Assignment"
SAVEPOINT = "structure_revision"
BASE_MODES = ("keep", "percent", "flat", "fixed")


def get_assignable_structures(company: str | None = None) -> list[dict]:
	"""Active, submitted salary structures, without the confidential ones the user may not see."""
	frappe.has_permission(ASSIGNMENT, "create", throw=True)
	hidden = confidential.get_hidden_structures()
	return frappe.get_list(
		"Salary Structure",
		filters={
			"docstatus": 1,
			"is_active": "Yes",
			**({"company": company} if company else {}),
			**({"name": ["not in", hidden]} if hidden else {}),
		},
		fields=["name", "company", "currency"],
		order_by="name asc",
		limit_page_length=0,
	)


def assign(employee: str, salary_structure: str, from_date: str, base: float) -> str:
	"""Gives the employee `salary_structure` with `base` from `from_date`, or from their joining date
	when that is later."""
	frappe.has_permission(ASSIGNMENT, "create", throw=True)
	return make_assignment(employee, salary_structure, from_date, base, get_latest(employee))


def revise(
	employees: list[str],
	from_date: str,
	salary_structure: str | None = None,
	base_mode: str = "keep",
	value: float = 0,
) -> dict:
	"""For employees who have a salary structure: a new assignment from `from_date`, on
	`salary_structure` (or each one's own structure) with a base that is kept, raised by `value` percent,
	raised by the amount `value`, or set to `value`. One employee that fails does not stop the others."""
	frappe.has_permission(ASSIGNMENT, "create", throw=True)
	if base_mode not in BASE_MODES:
		frappe.throw(_("Choose how the base changes: {0}.").format(", ".join(BASE_MODES)))
	if not salary_structure and base_mode == "keep":
		frappe.throw(_("Choose a new salary structure, a change of base, or both."))
	if not employees:
		frappe.throw(_("Choose the employees to revise."))

	done, failed = [], []
	for employee in employees:
		frappe.db.savepoint(SAVEPOINT)
		try:
			previous = get_latest(employee)
			if not previous:
				frappe.throw(_("{0} has no salary structure yet. Assign one first.").format(employee))
			base = new_base(flt(previous.base), base_mode, flt(value))
			make_assignment(
				employee, salary_structure or previous.salary_structure, from_date, base, previous
			)
			done.append(employee)
		except Exception as e:
			frappe.db.rollback(save_point=SAVEPOINT)
			failed.append({"name": employee, "error": frappe.utils.strip_html(str(e))})
	frappe.clear_messages()
	return {"done": done, "failed": failed}


def new_base(previous: float, mode: str, value: float) -> float:
	base = {
		"keep": previous,
		"percent": previous * (1 + value / 100),
		"flat": previous + value,
		"fixed": value,
	}[mode]
	if base < 0:
		frappe.throw(_("The new base would be below zero."))
	return round(base, 2)


def make_assignment(employee: str, salary_structure: str, from_date: str, base: float, previous) -> str:
	"""A submitted assignment that copies what the employee's previous one had and the new structure
	does not decide: the variable pay, the payroll payable account and, in the same currency, the
	income tax slab."""
	frappe.has_permission("Employee", "read", doc=employee, throw=True)
	if salary_structure in confidential.get_hidden_structures():
		frappe.throw(
			_("You may not assign salary structure {0}.").format(salary_structure), frappe.PermissionError
		)
	details = frappe.db.get_value("Employee", employee, ["company", "date_of_joining"], as_dict=True)
	from_date = max(getdate(from_date), getdate(details.date_of_joining))
	if employee in confidential.get_hidden_employees([employee], from_date):
		frappe.throw(_("You may not change the salary of {0}.").format(employee), frappe.PermissionError)

	structure = frappe.db.get_value(
		"Salary Structure", salary_structure, ["company", "currency", "is_active", "docstatus"], as_dict=True
	)
	if not structure or structure.docstatus != 1 or structure.is_active != "Yes":
		frappe.throw(_("Salary structure {0} is not active.").format(salary_structure))
	if structure.company != details.company:
		frappe.throw(
			_("Salary structure {0} belongs to {1}, not to {2}.").format(
				salary_structure, structure.company, details.company
			)
		)
	if flt(base) < 0:
		frappe.throw(_("The base cannot be below zero."))

	same_currency = previous and previous.currency == structure.currency
	doc = frappe.get_doc(
		{
			"doctype": ASSIGNMENT,
			"employee": employee,
			"company": details.company,
			"salary_structure": salary_structure,
			"currency": structure.currency,
			"from_date": from_date,
			"base": flt(base),
			"variable": flt(previous.variable) if previous else 0,
			"income_tax_slab": previous.income_tax_slab if same_currency else None,
			"payroll_payable_account": (previous.payroll_payable_account if same_currency else None)
			or frappe.get_cached_value("Company", details.company, "default_payroll_payable_account"),
		}
	).insert()
	doc.submit()
	return doc.name


def get_latest(employee: str):
	"""The employee's latest submitted assignment the user may see."""
	rows = frappe.get_list(
		ASSIGNMENT,
		filters={"employee": employee, "docstatus": 1},
		fields=[
			"name",
			"salary_structure",
			"base",
			"variable",
			"currency",
			"from_date",
			"income_tax_slab",
			"payroll_payable_account",
		],
		order_by="from_date desc",
		limit_page_length=1,
	)
	return rows[0] if rows else None

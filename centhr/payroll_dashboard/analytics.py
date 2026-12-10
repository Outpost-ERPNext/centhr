"""Analytics tab: the cycle's payroll by department, component and employee, over months, and against the books."""

from collections import defaultdict

import frappe
from frappe.utils import flt

from centhr.payroll_dashboard import gl_reco
from centhr.payroll_dashboard.scope import Scope, totals

MONTHS_COMPARED = 6
MAX_MONTHS_COMPARED = 24


def get_analytics(scope: Scope, view: str, cycles: int = MONTHS_COMPARED) -> dict:
	if view == "months":
		return by_month(scope, cycles)
	views = {
		"department": by_department,
		"component": by_component,
		"employee": by_employee,
		"months": by_month,
		"journal": gl_reco.reconcile,
	}
	if view not in views:
		frappe.throw(frappe._("Unknown analytics view {0}.").format(view))
	return views[view](scope)


def by_department(scope: Scope) -> dict:
	slips = scope.get_slips()
	groups = defaultdict(list)
	for slip in slips:
		groups[slip.department or frappe._("No department")].append(slip)
	rows = [{"department": name, **totals(members)} for name, members in groups.items()]
	# By cost: the department that costs most in gross pay first
	return {"rows": sorted(rows, key=lambda r: -r["gross_pay"]), "totals": totals(slips)}


def by_component(scope: Scope) -> dict:
	slips = scope.get_slips()
	if not slips:
		return {"rows": [], "totals": totals(slips)}
	details = frappe.get_all(
		"Salary Detail",
		filters={"parenttype": "Salary Slip", "parent": ["in", [s.name for s in slips]]},
		fields=["salary_component", "parentfield", "amount", "parent"],
	)
	groups = defaultdict(lambda: {"amount": 0.0, "slips": set()})
	for d in details:
		group = groups[(d.salary_component, d.parentfield)]
		group["amount"] += flt(d.amount)
		group["slips"].add(d.parent)
	rows = [
		{
			"salary_component": component,
			"type": "Earning" if field == "earnings" else "Deduction",
			"amount": g["amount"],
			"employees": len(g["slips"]),
		}
		for (component, field), g in groups.items()
	]
	return {"rows": sorted(rows, key=lambda r: (r["type"], -r["amount"])), "totals": totals(slips)}


def by_employee(scope: Scope) -> dict:
	slips = scope.get_slips()
	total_net = sum(s.net_pay or 0 for s in slips) or 1
	rows = [{**s, "share": flt(s.net_pay) / total_net * 100} for s in slips]
	return {"rows": sorted(rows, key=lambda r: -flt(r["net_pay"])), "totals": totals(slips)}


def by_month(scope: Scope, cycles: int = MONTHS_COMPARED) -> dict:
	"""The selected cycle and the `cycles` - 1 before it, oldest first."""
	cycles = min(max(int(cycles or MONTHS_COMPARED), 1), MAX_MONTHS_COMPARED)
	rows = []
	for back in range(cycles - 1, -1, -1):
		cycle = scope.previous(back) if back else scope
		rows.append({"from_date": cycle.from_date, "to_date": cycle.to_date, **totals(cycle.get_slips())})
	return {"rows": rows}

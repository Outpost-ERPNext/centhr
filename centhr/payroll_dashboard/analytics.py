"""Analytics tab: the cycle's payroll by department, component and employee, over months, and against the books."""

from collections import defaultdict

import frappe
from frappe.utils import flt

from centhr.payroll_dashboard import gl_reco
from centhr.payroll_dashboard.scope import Scope, totals

MONTHS_COMPARED = 6


def get_analytics(scope: Scope, view: str) -> dict:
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
	groups = defaultdict(list)
	for slip in scope.get_slips():
		groups[slip.department or frappe._("No department")].append(slip)
	rows = [{"department": name, **totals(slips)} for name, slips in groups.items()]
	return {"rows": sorted(rows, key=lambda r: -r["net_pay"])}


def by_component(scope: Scope) -> dict:
	slips = scope.get_slips(["name"])
	if not slips:
		return {"rows": []}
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
	return {"rows": sorted(rows, key=lambda r: (r["type"], -r["amount"]))}


def by_employee(scope: Scope) -> dict:
	slips = scope.get_slips()
	total_net = sum(s.net_pay or 0 for s in slips) or 1
	rows = [{**s, "share": flt(s.net_pay) / total_net * 100} for s in slips]
	return {"rows": sorted(rows, key=lambda r: -flt(r["net_pay"]))}


def by_month(scope: Scope) -> dict:
	rows = []
	for back in range(MONTHS_COMPARED - 1, -1, -1):
		cycle = scope.previous(back) if back else scope
		rows.append({"from_date": cycle.from_date, "to_date": cycle.to_date, **totals(cycle.get_slips())})
	return {"rows": rows}

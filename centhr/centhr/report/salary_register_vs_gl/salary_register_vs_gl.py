# Copyright (c) 2026, Outpost Work LLP and contributors
# For license information, please see license.txt

"""Salary Register vs GL: the Payroll Dashboard's reco of salary slips against their accrual journal
entries, for any dates and with an export, by GL account, by journal entry or by employee."""

import frappe
from frappe import _

from centhr.payroll_dashboard import gl_reco
from centhr.payroll_dashboard.scope import Scope


def execute(filters=None):
	filters = frappe._dict(filters or {})
	view = filters.get("view") or "account"
	if view not in gl_reco.VIEWS:
		frappe.throw(_("Choose a view: by account, by journal entry or by employee."))
	if not (filters.get("from_date") and filters.get("to_date")):
		frappe.throw(_("Choose the dates to reconcile."))
	result = gl_reco.reconcile(Scope.make(filters.from_date, filters.to_date, filters.get("company")))
	rows = gl_reco.view_rows(result, view, filters.get("status"))
	if view == "employee":
		rows = filter_employees(rows, filters)
	currency = (
		frappe.get_cached_value("Company", filters.get("company"), "default_currency")
		if filters.get("company")
		else None
	)
	for row in rows:
		row["currency"] = row.get("currency") or currency
	message = None
	if result["no_access"]:
		message = _("Reading the books needs access to journal entries, so only the salary register shows.")
	return get_columns(view), rows, message, None, get_summary(result["summary"], currency)


def filter_employees(rows: list[dict], filters) -> list[dict]:
	if filters.get("employee"):
		rows = [row for row in rows if row.get("employee") == filters.employee]
	if filters.get("department"):
		departments = {filters.department, *frappe.db.get_descendants("Department", filters.department)}
		rows = [row for row in rows if row.get("department") in departments]
	return rows


def get_columns(view: str) -> list[dict]:
	def money(label: str, fieldname: str) -> dict:
		return {
			"label": _(label),
			"fieldname": fieldname,
			"fieldtype": "Currency",
			"options": "currency",
			"width": 130,
		}

	status = {"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 110}
	columns = {
		"account": [
			{
				"label": _("GL Account"),
				"fieldname": "account",
				"fieldtype": "Link",
				"options": "Account",
				"width": 220,
			},
			{"label": _("Side"), "fieldname": "side", "fieldtype": "Data", "width": 70},
			{"label": _("Salary Components"), "fieldname": "components", "fieldtype": "Data", "width": 220},
			money("Salary Register", "register"),
			money("GL", "gl"),
			money("Variance", "variance"),
			status,
		],
		"journal": [
			{
				"label": _("Journal Entry"),
				"fieldname": "journal_entry",
				"fieldtype": "Link",
				"options": "Journal Entry",
				"width": 160,
			},
			{"label": _("Payroll Entry"), "fieldname": "payroll_entries", "fieldtype": "Data", "width": 160},
			{"label": _("Salary Slips"), "fieldname": "slips", "fieldtype": "Int", "width": 90},
			money("Net Pay (Register)", "register"),
			money("Payroll Payable (GL)", "gl"),
			money("Variance", "variance"),
			status,
		],
		"employee": [
			{
				"label": _("Employee"),
				"fieldname": "employee",
				"fieldtype": "Link",
				"options": "Employee",
				"width": 120,
			},
			{"label": _("Employee Name"), "fieldname": "employee_name", "fieldtype": "Data", "width": 160},
			{
				"label": _("Department"),
				"fieldname": "department",
				"fieldtype": "Link",
				"options": "Department",
				"width": 140,
			},
			{
				"label": _("Salary Slip"),
				"fieldname": "name",
				"fieldtype": "Link",
				"options": "Salary Slip",
				"width": 160,
			},
			money("Earnings", "gross_pay"),
			money("Earnings (GL)", "journal_earnings"),
			money("Earnings Variance", "earnings_variance"),
			money("Deductions", "total_deduction"),
			money("Deductions (GL)", "journal_deductions"),
			money("Deductions Variance", "deductions_variance"),
			money("Net Pay", "net_pay"),
			money("Payable (GL)", "journal_net"),
			money("Net Variance", "variance"),
			{
				"label": _("Journal Entry"),
				"fieldname": "journal_entry",
				"fieldtype": "Link",
				"options": "Journal Entry",
				"width": 150,
			},
			{**status, "fieldname": "journal_status"},
		],
	}[view]
	columns.append(
		{
			"label": _("Currency"),
			"fieldname": "currency",
			"fieldtype": "Link",
			"options": "Currency",
			"hidden": 1,
		}
	)
	return columns


def get_summary(summary: dict, currency: str | None) -> list[dict]:
	def card(label: str, value, indicator: str = "Blue", datatype: str = "Currency") -> dict:
		return {
			"label": _(label),
			"value": value,
			"indicator": indicator,
			"datatype": datatype,
			"currency": currency,
		}

	def tone(variance: float) -> str:
		return "Red" if abs(variance) >= gl_reco.TOLERANCE else "Green"

	return [
		card(
			"Journal Entries Matched",
			f"{summary['matched_journals']} / {summary['journals']}",
			"Green" if summary["matched_journals"] == summary["journals"] else "Red",
			"Data",
		),
		card("Debits: Register", summary["register_debit"]),
		card("Debits: GL", summary["gl_debit"]),
		card("Debit Variance", summary["debit_variance"], tone(summary["debit_variance"])),
		card("Credits: Register", summary["register_credit"]),
		card("Credits: GL", summary["gl_credit"]),
		card("Credit Variance", summary["credit_variance"], tone(summary["credit_variance"])),
		card("Slips Without a JV", summary["missing"], "Orange" if summary["missing"] else "Green", "Int"),
	]

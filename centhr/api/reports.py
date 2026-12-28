"""The HRMS reports on the Reports pages of the CentHR app. HRMS makes the figures; this checks who
may see them and gives the total row apart from the rows."""

import erpnext
import frappe
from frappe import _
from frappe.desk.query_report import run
from frappe.utils.xlsxutils import build_xlsx_response

from centhr.pms.company_access import get_companies

REPORTS = ("Employee Leave Balance", "Salary Register")
ROLES = ("HR Manager", "HR User")
# Frappe checks that the user may open the records chosen in these filters
LINK_FILTERS = [
	{"fieldname": fieldname, "fieldtype": "Link", "options": doctype}
	for fieldname, doctype in (("company", "Company"), ("department", "Department"), ("employee", "Employee"))
]


@frappe.whitelist()
def run_report(report: str, filters: dict | str) -> dict:
	filters = {key: value for key, value in frappe.parse_json(filters).items() if value not in (None, "")}
	check_access(report, filters.get("company"))
	if report == "Salary Register":
		# Without a currency the report shows unconverted amounts as company currency
		filters.setdefault("currency", erpnext.get_company_currency(filters["company"]))

	# A report that Frappe has set to "prepared" after a slow run would give no rows
	result = run(report, filters, ignore_prepared_report=True, js_filters=LINK_FILTERS)
	columns, rows = result["columns"], list(result["result"] or [])
	total = None
	if rows and isinstance(rows[-1], list):
		total = dict(zip([column["fieldname"] for column in columns], rows.pop(), strict=False))
	return {"columns": [column for column in columns if is_visible(column)], "rows": rows, "total": total}


@frappe.whitelist()
def export_report(report: str, filters: dict | str) -> None:
	"""The report as an Excel file, for everyone who may run it."""
	result = run_report(report, filters)
	filters = frappe.parse_json(filters)
	rows = result["rows"] + ([result["total"]] if result["total"] else [])
	data = [[column["label"] for column in result["columns"]]]
	data += [[row.get(column["fieldname"]) for column in result["columns"]] for row in rows]
	build_xlsx_response(data, f"{report} {filters.get('from_date')} to {filters.get('to_date')}")


def check_access(report: str, company: str | None) -> None:
	if report not in REPORTS:
		frappe.throw(_("Report {0} is not available here.").format(report), frappe.PermissionError)
	frappe.only_for(ROLES)
	if not company:
		frappe.throw(_("Select a company."))
	companies = get_companies()
	if companies is not None and company not in companies:
		frappe.throw(_("You do not have access to company {0}.").format(company), frappe.PermissionError)


def is_visible(column: dict) -> bool:
	"""Salary Register gives a column that has no values a negative width."""
	return not column.get("hidden") and int(column.get("width") or 0) >= 0

import frappe
from frappe.rate_limiter import rate_limit


def get_context(context):
	# do your magic here
	pass


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=60, seconds=60 * 10)
def get_employee_details(employee: str) -> dict:
	"""Department and Line Manager (Reports To) of the web form; guests cannot read Employee."""
	details = frappe.db.get_value(
		"Employee", {"name": employee, "status": "Active"}, ["department", "reports_to"], as_dict=True
	)
	if not details:
		return {}

	line_manager = ""
	if details.reports_to:
		name = frappe.db.get_value("Employee", details.reports_to, "employee_name")
		line_manager = f"{(name or '').strip()} ({details.reports_to})"
	return {"department": details.department or "", "line_manager": line_manager}

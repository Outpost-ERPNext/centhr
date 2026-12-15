"""The employees a PMS dashboard lists: the active ones the user may see, narrowed by its filters."""

import frappe

from centhr.pms import permissions

FIELDS = ["name", "employee_name", "company", "department", "designation"]


def get_employees(
	company: str | None = None,
	department: str | None = None,
	designation: str | None = None,
	employee: str | None = None,
) -> list:
	"""HR sees every employee of their companies (the hooks in company_access); everyone else sees
	their direct reports."""
	chosen = {"company": company, "department": department, "designation": designation, "name": employee}
	filters = {"status": "Active", **{field: value for field, value in chosen.items() if value}}

	user = frappe.session.user
	if permissions.is_hr(user):
		return frappe.get_list(
			"Employee", filters=filters, fields=FIELDS, order_by="employee_name asc", limit=0
		)
	filters["reports_to"] = permissions.get_employee(user) or "-"
	return frappe.get_all("Employee", filters=filters, fields=FIELDS, order_by="employee_name asc")


def get_filter_options(
	company: str | None = None, department: str | None = None, designation: str | None = None
) -> dict:
	"""What the Designation and Employee filters offer: the designations held in the department, and
	the employees of the department and designation."""
	in_department = get_employees(company, department)
	return {
		"designations": sorted({e.designation for e in in_department if e.designation}),
		"employees": [
			{"value": e.name, "label": f"{e.employee_name} ({e.name})"}
			for e in in_department
			if not designation or e.designation == designation
		],
	}

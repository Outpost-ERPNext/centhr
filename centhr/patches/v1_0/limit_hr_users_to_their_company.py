import frappe

from centhr.pms.company_access import HR_ROLES, follow_employee_company


def execute():
	"""HR users linked to an Employee work for that employee's whole company, and only for it."""
	users = frappe.get_all(
		"Has Role",
		filters={"role": ["in", list(HR_ROLES)], "parenttype": "User"},
		pluck="parent",
		distinct=True,
	)
	for user in users:
		follow_employee_company(user)

import frappe


def execute():
	"""Weights are submitted per department now. A department whose employees have a questionnaire already
	counts as submitted; HR submits the others."""
	setups = frappe.get_all("PMS 360 Degree", fields=["name", "company", "fiscal_year", "quarter"])
	for setup in setups:
		used = frappe.get_all(
			"PMS Questionnaire",
			filters={"company": setup.company, "fiscal_year": setup.fiscal_year, "quarter": setup.quarter},
			pluck="department",
			distinct=True,
		)
		frappe.db.set_value(
			"PMS 360 Degree Departments",
			{"parent": setup.name, "department": ["in", used or [""]]},
			"submitted",
			1,
			update_modified=False,
		)

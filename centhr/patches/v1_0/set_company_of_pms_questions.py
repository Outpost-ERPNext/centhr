import frappe


def execute():
	"""A question of one department belongs to that department's company. The others stay shared."""
	questions = frappe.get_all(
		"PMS Question", filters={"department": ["is", "set"]}, fields=["name", "department"]
	)
	for question in questions:
		company = frappe.db.get_value("Department", question.department, "company")
		frappe.db.set_value("PMS Question", question.name, "company", company, update_modified=False)

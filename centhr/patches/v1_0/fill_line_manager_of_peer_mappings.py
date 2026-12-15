import frappe


def execute():
	"""Peer mappings were saved without the name and designation of the line manager."""
	for name, line_manager in frappe.get_all(
		"PMS Employee Relationship", fields=["name", "line_manager"], as_list=True
	):
		manager = frappe.db.get_value(
			"Employee", line_manager, ["employee_name", "designation"], as_dict=True
		) if line_manager else None
		if manager:
			frappe.db.set_value(
				"PMS Employee Relationship",
				name,
				{
					"line_manager_name": manager.employee_name,
					"line_manager_designation": manager.designation,
				},
				update_modified=False,
			)

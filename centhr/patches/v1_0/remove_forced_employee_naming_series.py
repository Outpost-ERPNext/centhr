import frappe


def execute():
	"""Give Employee back ERPNext's own naming series list (Document Naming Settings)."""
	frappe.db.delete(
		"Property Setter",
		{"doc_type": "Employee", "field_name": "naming_series", "property": ("in", ["options", "default"])},
	)
	frappe.clear_cache(doctype="Employee")

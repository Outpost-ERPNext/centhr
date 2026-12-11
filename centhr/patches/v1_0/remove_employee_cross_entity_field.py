import frappe


def execute():
	"""Remove the unused Cross Entity field from Employee, with its column."""
	frappe.delete_doc("Custom Field", "Employee-cross_entity", ignore_missing=True, force=True)
	frappe.db.delete("Property Setter", {"doc_type": "Employee", "field_name": "cross_entity"})
	if frappe.db.has_column("Employee", "cross_entity"):
		frappe.db.sql_ddl("alter table `tabEmployee` drop column `cross_entity`")
	frappe.clear_cache(doctype="Employee")

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_field


def create_custom_fields():
	custom_fields = {
		"Holiday List": [
			{
				"fieldname": "company",
				"fieldtype": "Link",
				"label": "Company",
				"options": "Company",
				"insert_after": "total_holidays",
				"reqd": 1,
			},
			{
				"fieldname": "is_active",
				"fieldtype": "Check",
				"label": "Is Active",
				"insert_after": "company",
				# A new holiday list starts as the company's active list
				"default": "1",
			},
		]
	}

	for doctype, fields in custom_fields.items():
		for field in fields:
			existing = frappe.db.get_value(
				"Custom Field", {"dt": doctype, "fieldname": field["fieldname"]}, ["name", "default"], as_dict=True
			)
			if not existing:
				create_custom_field(doctype, field)
			elif "default" in field and existing.default != field["default"]:
				# Fields made before a default was added get it on the next migrate
				frappe.db.set_value("Custom Field", existing.name, "default", field["default"])
			else:
				continue
			frappe.db.commit()
			frappe.clear_cache(doctype=doctype)


def delete_custom_fields():
	custom_fields_to_delete = {"Holiday List": ["company", "is_active"]}

	for doctype, fields in custom_fields_to_delete.items():
		for field_name in fields:
			if frappe.db.exists("Custom Field", {"dt": doctype, "fieldname": field_name}):
				frappe.delete_doc("Custom Field", f"{doctype}-{field_name}", ignore_missing=True)
				frappe.db.commit()
				frappe.clear_cache(doctype=doctype)


def validate_cross_company(doc, method=None):
	if not doc.cross_company_reports:
		doc.cross_company = None
		return
	if doc.cross_company == doc.company:
		frappe.throw(_("Employee Company and Cross Reporting Company cannot be the same"))

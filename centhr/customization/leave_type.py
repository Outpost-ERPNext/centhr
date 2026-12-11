import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields as make_custom_fields

# Not required: an empty company means the leave type is for every company
CUSTOM_FIELDS = {
	"Leave Type": [
		{
			"fieldname": "company",
			"fieldtype": "Link",
			"label": "Company",
			"options": "Company",
			"insert_after": "leave_type_name",
			"in_standard_filter": 1,
		}
	]
}


def create_custom_fields():
	make_custom_fields(CUSTOM_FIELDS, update=True)


def delete_custom_fields():
	for doctype, fields in CUSTOM_FIELDS.items():
		for field in fields:
			frappe.delete_doc("Custom Field", f"{doctype}-{field['fieldname']}", ignore_missing=True)
		frappe.clear_cache(doctype=doctype)

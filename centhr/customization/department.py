import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_field

COLUMN_BREAK = "Department-column_break_9"


def create_custom_fields():
	custom_fields = {
		"Department": [
			{
				"fieldname": "head_of_department",
				"fieldtype": "Link",
				"label": "Head of Department",
				"options": "User",
				"insert_after": "payroll_cost_center",
				"reqd": 1,
			}
		]
	}

	for doctype, fields in custom_fields.items():
		for field in fields:
			if not frappe.db.exists("Custom Field", {"dt": doctype, "fieldname": field["fieldname"]}):
				create_custom_field(doctype, field)

	move_column_break("head_of_department")


def delete_custom_fields():
	move_column_break("payroll_cost_center")
	frappe.delete_doc("Custom Field", "Department-head_of_department", ignore_missing=True)
	frappe.clear_cache(doctype="Department")


def move_column_break(insert_after):
	# HRMS also puts its column break after Payroll Cost Center. With both there, Frappe shows
	# Head of Department at the end of the form, below the approvers.
	frappe.db.set_value("Custom Field", COLUMN_BREAK, "insert_after", insert_after)
	frappe.clear_cache(doctype="Department")


def allow_default_departments(doc, method=None):
	# ERPNext sets this flag while it creates the departments of a new company, which have no head yet
	if doc.is_new() and frappe.local.flags.ignore_update_nsm:
		doc.flags.ignore_mandatory = True

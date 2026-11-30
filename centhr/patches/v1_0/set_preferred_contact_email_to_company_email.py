import frappe


def execute():
	"""Preferred Contact Email is read only now, so set it to Company Email on existing employees.

	A read-only field with no value is hidden on the form, so blank records must get a value.
	"""
	employee = frappe.qb.DocType("Employee")
	(
		frappe.qb.update(employee)
		.set(employee.prefered_contact_email, "Company Email")
		.set(employee.prefered_email, employee.company_email)
	).run()

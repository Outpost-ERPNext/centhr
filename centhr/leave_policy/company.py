"""The company of a Leave Type or Leave Policy: an employee only gets those of their own company, or with no company."""

import frappe
from frappe import _


def get_company(doctype: str, name: str) -> str | None:
	# The company field is a Custom Field; before migrate creates it, every record is for all companies
	if not frappe.get_meta(doctype).has_field("company"):
		return None
	return frappe.get_cached_value(doctype, name, "company")


def leave_type_company(leave_type: str) -> str | None:
	return get_company("Leave Type", leave_type)


def is_for_company(leave_type: str, company: str | None) -> bool:
	leave_type_company_ = leave_type_company(leave_type)
	return not leave_type_company_ or leave_type_company_ == company


def validate_leave_allocation(doc, method=None):
	# Record sync and migration copy existing data as it is
	if frappe.flags.centhr_migration or not doc.leave_type or not doc.company:
		return
	if not is_for_company(doc.leave_type, doc.company):
		frappe.throw(
			_("Leave Type {0} belongs to company {1}. It cannot be allocated to an employee of {2}.").format(
				frappe.bold(doc.leave_type), frappe.bold(leave_type_company(doc.leave_type)), frappe.bold(doc.company)
			),
			title=_("Wrong company"),
		)


def validate_leave_policy(doc, method=None):
	"""A company's policy may only hold that company's leave types and those with no company."""
	company = doc.get("company")
	if frappe.flags.centhr_migration or not company:
		return
	for row in doc.leave_policy_details:
		if row.leave_type and not is_for_company(row.leave_type, company):
			frappe.throw(
				_("Row {0}: Leave Type {1} belongs to company {2}, not {3}.").format(
					row.idx, frappe.bold(row.leave_type), frappe.bold(leave_type_company(row.leave_type)), frappe.bold(company)
				),
				title=_("Wrong company"),
			)


def validate_leave_policy_assignment(doc, method=None):
	if frappe.flags.centhr_migration or not doc.leave_policy or not doc.company:
		return
	policy_company = get_company("Leave Policy", doc.leave_policy)
	if policy_company and policy_company != doc.company:
		frappe.throw(
			_("Leave Policy {0} belongs to company {1}. It cannot be assigned to an employee of {2}.").format(
				frappe.bold(doc.leave_policy), frappe.bold(policy_company), frappe.bold(doc.company)
			),
			title=_("Wrong company"),
		)

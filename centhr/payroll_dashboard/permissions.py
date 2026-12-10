"""Who may submit salary slips. CentHr Settings can name the roles that may; with none named, the
standard Salary Slip permissions decide alone."""

import frappe
from frappe import _

SETTINGS = "CentHr Settings"
SUBMITTER_FIELD = "salary_slip_submitter_roles"
SUBMIT_ALL_ROLE = "System Manager"


def get_submitter_roles() -> list[str]:
	"""The roles CentHr Settings lets submit salary slips; empty when it names none."""
	return frappe.get_all(
		"Has Role",
		filters={"parenttype": SETTINGS, "parent": SETTINGS, "parentfield": SUBMITTER_FIELD},
		pluck="role",
		order_by="idx asc",
	)


def may_submit_by_role(user: str | None = None) -> bool:
	"""Whether the submitter roles of CentHr Settings let the user submit salary slips."""
	user = user or frappe.session.user
	roles = get_submitter_roles()
	if not roles or user == "Administrator":
		return True
	return bool({*roles, SUBMIT_ALL_ROLE}.intersection(frappe.get_roles(user)))


def can_submit_slips(user: str | None = None) -> bool:
	"""Whether the user may submit salary slips: the Salary Slip permission and the submitter roles."""
	user = user or frappe.session.user
	return bool(frappe.has_permission("Salary Slip", "submit", user=user)) and may_submit_by_role(user)


def check_can_submit_slips(user: str | None = None) -> None:
	if not may_submit_by_role(user):
		frappe.throw(_("You do not have permission to submit Salary Slips."), frappe.PermissionError)


def check_slip_submission(doc, method=None) -> None:
	"""Salary Slip `before_submit`: covers the dashboard, the payroll run and Desk alike."""
	check_can_submit_slips()


def save_submitter_roles(roles: list[str]) -> None:
	"""Saved through the document, so only those who may change CentHr Settings can."""
	settings = frappe.get_doc(SETTINGS)
	settings.set(SUBMITTER_FIELD, [{"role": role} for role in dict.fromkeys(roles) if role])
	settings.save()


def may_act_for(doctype: str, ptype: str, company: str, user: str | None = None) -> bool:
	"""Whether the user may `ptype` a `doctype` record of the company: a role lets them, and no user
	permission keeps them to other companies."""
	doc = frappe.get_doc({"doctype": doctype, "company": company})
	return bool(frappe.has_permission(doctype, ptype, doc=doc, user=user))


def check_may_act_for(doctype: str, ptype: str, company: str) -> None:
	"""Code that writes with `ignore_permissions` for a company asks this first."""
	if not company or not may_act_for(doctype, ptype, company):
		frappe.throw(
			_("You do not have permission to {0} {1} records of {2}.").format(_(ptype), _(doctype), company),
			frappe.PermissionError,
		)

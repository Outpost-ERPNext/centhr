"""Which companies an HR user works for.

Super HR and System Managers see every company. Any other HR user sees the company of the Employee
their login belongs to, and the companies a User Permission gives them. An HR user with neither sees
no company at all: nobody sees everything just because nobody restricted them.
"""

import frappe
from frappe import _
from frappe.permissions import add_permission, add_user_permission, remove_user_permission, update_permission_property

SUPER_HR = "Super HR"
EVERY_COMPANY_ROLES = {SUPER_HR, "System Manager"}
HR_ROLES = {*EVERY_COMPANY_ROLES, "HR Manager", "HR User"}
READ_ONLY_TYPES = ("read", "select", "report", "print", "email", "export")


def is_hr(user: str) -> bool:
	return user == "Administrator" or bool(HR_ROLES.intersection(frappe.get_roles(user)))


def get_companies(user: str | None = None) -> set[str] | None:
	"""None means every company."""
	user = user or frappe.session.user
	if user == "Administrator" or EVERY_COMPANY_ROLES.intersection(frappe.get_roles(user)):
		return None
	companies = set(
		frappe.get_all("User Permission", filters={"user": user, "allow": "Company"}, pluck="for_value")
	)
	companies.add(frappe.db.get_value("Employee", {"user_id": user}, "company"))
	return companies - {None}


@frappe.whitelist()
def get_my_companies() -> list[str] | None:
	"""For the screens: None when the user works for every company, else the companies they may use.
	A user with exactly one company gets it set, and locked, on every form."""
	companies = get_companies() if is_hr(frappe.session.user) else None
	return None if companies is None else sorted(companies)


def check_company(company: str) -> None:
	"""For methods that act on a whole company, where there is no document to check."""
	frappe.has_permission("Company", "read", doc=company, throw=True)
	companies = get_companies()
	if companies is not None and company not in companies:
		frappe.throw(_("You do not have access to company {0}.").format(company), frappe.PermissionError)


# permission_query_conditions and has_permission hooks. They only narrow what HR sees; the roles and
# the rules for employees and line managers are checked besides them.


def get_company_conditions(user: str | None = None, doctype: str | None = None) -> str | None:
	user = user or frappe.session.user
	companies = get_companies(user) if is_hr(user) else None
	return None if companies is None else in_companies(doctype, companies)


def get_optional_company_conditions(user: str | None = None, doctype: str | None = None) -> str | None:
	"""For records that may be shared by all companies: those without a company stay visible."""
	companies = get_company_conditions(user, doctype)
	return companies and f"({companies} or ifnull(`tab{doctype}`.company, '') = '')"


def get_employee_conditions(user: str | None = None, doctype: str | None = None) -> str | None:
	"""An HR user without a company still opens their own record."""
	user = user or frappe.session.user
	companies = get_company_conditions(user, "Employee")
	return companies and f"({companies} or `tabEmployee`.user_id = {frappe.db.escape(user)})"


def get_question_conditions(user: str | None = None, doctype: str | None = None) -> str | None:
	"""A question without a company is shared by all of them."""
	companies = get_company_conditions(user, "PMS Question")
	return companies and f"({companies} or ifnull(`tabPMS Question`.company, '') = '')"


def has_company_permission(doc, ptype: str | None = None, user: str | None = None) -> bool:
	user = user or frappe.session.user
	if not is_hr(user):
		return True
	companies = get_companies(user)
	return companies is None or get_companies_of(doc) <= companies


def has_employee_permission(doc, ptype: str | None = None, user: str | None = None) -> bool:
	user = user or frappe.session.user
	return get_saved(doc, "user_id") == user or has_company_permission(doc, ptype, user)


def has_question_permission(doc, ptype: str | None = None, user: str | None = None) -> bool:
	"""Every company reads the shared questions; only Super HR changes them."""
	user = user or frappe.session.user
	shared = not doc.is_new() and not get_saved(doc, "company")
	if shared and is_hr(user) and ptype not in READ_ONLY_TYPES:
		return get_companies(user) is None
	return has_company_permission(doc, ptype, user)


def get_companies_of(doc) -> set[str]:
	"""The company the record is for and the one it was saved with, so that a save cannot take over a
	record of another company. A new record gets its company on save; until then its employee says it."""
	employee = doc.get("employee") or doc.get("reviewee")
	company = doc.get("company") or (employee and frappe.db.get_value("Employee", employee, "company"))
	return {company, get_saved(doc, "company")} - {None, ""}


def get_saved(doc, field: str) -> str | None:
	return None if doc.is_new() else frappe.db.get_value(doc.doctype, doc.name, field)


def in_companies(doctype: str, companies: set[str]) -> str:
	if not companies:
		return "1=0"
	names = ", ".join(frappe.db.escape(company) for company in sorted(companies))
	return f"`tab{doctype}`.company in ({names})"


def create_super_hr_role() -> None:
	"""Given besides HR Manager, which holds the permissions on the records themselves."""
	if not frappe.db.exists("Role", SUPER_HR):
		frappe.get_doc({"doctype": "Role", "role_name": SUPER_HR, "desk_access": 1}).insert(
			ignore_permissions=True
		)


# User Permissions of HR users


def on_employee_update(doc, method=None) -> None:
	if not doc.user_id:
		return
	before = doc.get_doc_before_save()
	if before and before.company != doc.company and is_hr(doc.user_id):
		remove_user_permission("Company", before.company, doc.user_id, ignore_permissions=True)
	follow_employee_company(doc.user_id)


def on_user_update(doc, method=None) -> None:
	follow_employee_company(doc.name)


def follow_employee_company(user: str) -> None:
	"""Linking a login to an Employee makes ERPNext limit it to that one employee and their company.
	HR works for the whole company, so the first limit goes; for Super HR both do."""
	if not is_hr(user):
		return
	employee = frappe.db.get_value("Employee", {"user_id": user}, ["name", "company"], as_dict=True)
	if not employee:
		return

	remove_user_permission("Employee", employee.name, user, ignore_permissions=True)
	if get_companies(user) is None:
		remove_user_permission("Company", employee.company, user, ignore_permissions=True)
	elif not has_company(user, employee.company):
		add_user_permission("Company", employee.company, user, ignore_permissions=True)


def has_company(user: str, company: str) -> bool:
	return bool(
		frappe.db.exists("User Permission", {"user": user, "allow": "Company", "for_value": company})
	)


# Documents that only the Employee role could open, which an HR login without an Employee cannot

READ_DOCTYPES = ("Fiscal Year",)
HR_MANAGED_DOCTYPES = ("Employee Advance", "Overtime Slip")
HR_ACCESS_ROLES = (SUPER_HR, "HR Manager", "HR User")
HR_RIGHTS = ("read", "select", "write", "create", "submit", "cancel", "report", "export", "print", "email")


def grant_reference_access() -> None:
	"""HR picks the Fiscal Year on its forms and handles advances and overtime of the company, whether
	or not their own login is linked to an Employee."""
	for doctype in READ_DOCTYPES:
		grant(doctype, ("read", "select"))
	for doctype in HR_MANAGED_DOCTYPES:
		grant(doctype, HR_RIGHTS)


def grant(doctype: str, rights: tuple[str, ...]) -> None:
	submittable = frappe.get_meta(doctype).is_submittable
	for role in HR_ACCESS_ROLES:
		if not frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": role, "permlevel": 0}):
			add_permission(doctype, role, 0)
		for right in rights:
			if submittable or right not in ("submit", "cancel"):
				update_permission_property(doctype, role, 0, right, 1)

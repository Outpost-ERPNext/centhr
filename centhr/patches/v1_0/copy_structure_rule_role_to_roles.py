import frappe

RULE = "Payroll Structure Rule"


def execute():
	"""A confidential salary structure now takes several roles: its one Allowed Role becomes the first."""
	if not frappe.db.has_column(RULE, "allowed_role"):
		return
	rule = frappe.qb.DocType(RULE)
	rows = (
		frappe.qb.from_(rule)
		.select(rule.name, rule.allowed_role)
		.where(rule.allowed_role.isnotnull() & (rule.allowed_role != ""))
		.run(as_dict=True)
	)
	for row in rows:
		if frappe.db.exists("Has Role", {"parenttype": RULE, "parent": row.name, "role": row.allowed_role}):
			continue
		frappe.get_doc(
			{
				"doctype": "Has Role",
				"parenttype": RULE,
				"parent": row.name,
				"parentfield": "allowed_roles",
				"role": row.allowed_role,
				"idx": 1,
			}
		).db_insert()
	frappe.cache.delete_value("centhr_confidential_structure_rules")

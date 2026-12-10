import frappe


def execute():
	"""A statutory obligation can now have several liability accounts. Each one saved before keeps
	its single account as its first, so the Compliance tab reads it as it did."""
	have_accounts = set(
		frappe.get_all(
			"Statutory Obligation Account", filters={"parenttype": "Statutory Obligation"}, pluck="parent"
		)
	)
	for obligation in frappe.get_all(
		"Statutory Obligation",
		filters={"liability_account": ["is", "set"]},
		fields=["name", "liability_account"],
	):
		if obligation.name in have_accounts:
			continue
		frappe.get_doc(
			{
				"doctype": "Statutory Obligation Account",
				"parent": obligation.name,
				"parenttype": "Statutory Obligation",
				"parentfield": "accounts",
				"idx": 1,
				"account": obligation.liability_account,
			}
		).db_insert()

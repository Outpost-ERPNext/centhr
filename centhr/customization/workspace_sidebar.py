import frappe

SIDEBAR = "HR Setup"
AFTER = "Employee"
ITEM = {
	"label": "Department Transfer",
	"link_to": "Department Transfer",
	"link_type": "DocType",
	"type": "Link",
	"icon": "arrow-left-right",
	"child": 0,
	"indent": 0,
	"collapsible": 1,
	"keep_closed": 0,
	"show_arrow": 0,
}


def add_department_transfer():
	"""Lists Department Transfer under Employee in the Desk HR Setup sidebar. The sidebar belongs to hrms, so
	the row is inserted on its own: saving the sidebar in developer mode would rewrite hrms' JSON file."""
	if not frappe.db.exists("Workspace Sidebar", SIDEBAR):
		return
	items = frappe.get_all(
		"Workspace Sidebar Item",
		filters={"parent": SIDEBAR, "parenttype": "Workspace Sidebar"},
		fields=["name", "link_to", "idx"],
		order_by="idx",
	)
	if any(row.link_to == ITEM["link_to"] for row in items):
		return
	anchor = next((row for row in items if row.link_to == AFTER), None)
	idx = anchor.idx + 1 if anchor else len(items) + 1

	# Make room so the new row sits right after Employee
	for row in items:
		if row.idx >= idx:
			frappe.db.set_value("Workspace Sidebar Item", row.name, "idx", row.idx + 1, update_modified=False)
	frappe.get_doc(
		{
			**ITEM,
			"doctype": "Workspace Sidebar Item",
			"parent": SIDEBAR,
			"parenttype": "Workspace Sidebar",
			"parentfield": "items",
			"idx": idx,
		}
	).db_insert()
	frappe.clear_cache()

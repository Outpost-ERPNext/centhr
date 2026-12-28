// Copyright (c) 2026, Outpost Work LLP and contributors
// For license information, please see license.txt

frappe.ui.form.on("Department Transfer", {
	setup(frm) {
		// Pick the company first: only its active employees and its departments
		frm.set_query("employee", () => ({
			query: "erpnext.controllers.queries.employee_query",
			filters: { status: "Active", ...(frm.doc.company ? { company: frm.doc.company } : {}) },
		}));
		frm.set_query("new_department", () => ({
			filters: frm.doc.company ? { company: frm.doc.company } : {},
		}));
	},

	company(frm) {
		// The employee and departments may belong to the previous company
		for (const field of ["employee", "employee_name", "old_department", "old_designation", "new_department"]) {
			if (frm.doc[field]) frm.set_value(field, null);
		}
	},
});

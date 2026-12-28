// Copyright (c) 2026, Outpost Work LLP and contributors
// For license information, please see license.txt

const COMPANY_FILTERS = {
	channel: { disabled: 0 },
	cost_center: { is_group: 0 },
	payment_account: { is_group: 0, account_type: ["in", ["Bank", "Cash"]] },
	payroll_payable_account: { is_group: 0, account_type: "Payable" },
};

frappe.ui.form.on("CentHr Settings", {
	setup(frm) {
		for (const [fieldname, filters] of Object.entries(COMPANY_FILTERS)) {
			frm.set_query(fieldname, "payroll_cost_centers", (doc, cdt, cdn) => ({
				filters: { ...filters, company: locals[cdt][cdn].company || "" },
			}));
		}
	},
});

frappe.ui.form.on("Payroll Cost Center Default", {
	company(frm, cdt, cdn) {
		// They belong to the company chosen before
		for (const fieldname of Object.keys(COMPANY_FILTERS)) {
			frappe.model.set_value(cdt, cdn, fieldname, null);
		}
	},
});

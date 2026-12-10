// Copyright (c) 2026, Outpost Work LLP and contributors
// For license information, please see license.txt

frappe.query_reports["Salary Register vs GL"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company"), reqd: 1 },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.month_start(), reqd: 1 },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.month_end(), reqd: 1 },
		{
			fieldname: "view",
			label: __("View"),
			fieldtype: "Select",
			options: [
				{ value: "account", label: __("By account") },
				{ value: "journal", label: __("By journal entry") },
				{ value: "employee", label: __("By employee") },
			],
			default: "account",
			reqd: 1,
		},
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: ["", "Matched", "Variance", "JV variance", "Missing JV", "Not in GL", "Only in GL"] },
		{ fieldname: "department", label: __("Department"), fieldtype: "Link", options: "Department", depends_on: "eval:doc.view=='employee'" },
		{ fieldname: "employee", label: __("Employee"), fieldtype: "Link", options: "Employee", depends_on: "eval:doc.view=='employee'" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data)
		if (data && column.fieldname.endsWith("variance") && Math.abs(data[column.fieldname] || 0) >= 1) {
			value = `<span style="color: var(--red-600)">${value}</span>`
		}
		return value
	},
};

# Copyright (c) 2026, Outpost Work LLP and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from centhr.api.migrate.generic import GenericMigrator, split_fields, validate_fields, validate_row
from centhr.api.migrate.registry import (
	MIGRATORS,
	TOOL,
	add_missing_standard_rows,
	section_of,
	sync_logger_options,
	sync_tool_fields,
)


class CentHrSettings(Document):
	def validate(self):
		self.validate_iou_approvers()
		self.validate_migration_doctypes()
		self.validate_payroll_cost_centers()

	def on_update(self):
		# A custom section gets its tab on the Migration Tool once it is saved
		sync_tool_fields(self)
		sync_logger_options(self)

	def validate_payroll_cost_centers(self):
		"""One row per company, naming a ledger cost centre of that company."""
		seen = set()
		for row in self.payroll_cost_centers:
			if row.company in seen:
				frappe.throw(
					_("Row {0}: {1} has a payroll cost center already.").format(row.idx, row.company)
				)
			seen.add(row.company)
			validate_payroll_cost_center(row.company, row.cost_center)

	def validate_migration_doctypes(self):
		"""Built-in sections stay listed, so they are turned off rather than removed; added DocTypes
		must be records the generic migrator can copy, under a section name of their own."""
		add_missing_standard_rows(self)
		tool_fields = {df.fieldname for df in frappe.get_meta(TOOL).fields if not df.get("is_custom_field")}
		seen = set()
		for row in self.migration_doctypes:
			row.section = section_of(row.reference_doctype)
			if row.section in seen:
				frappe.throw(
					_("Row {0}: {1} is listed twice").format(row.idx, row.reference_doctype),
					title=_("Migration"),
				)
			seen.add(row.section)

			row.is_standard = int(row.section in MIGRATORS)
			if row.is_standard:
				# fill_standard_rows (via add_missing_standard_rows) set the code's values where empty
				migrator = MIGRATORS[row.section]
				if "name" in split_fields(row.duplicate_fields):
					frappe.throw(
						_("Row {0}: built-in sections cannot match by name").format(row.idx),
						title=_("Migration"),
					)
				own_fields = (*migrator.list_fields, *migrator.duplicate_fields)
				validate_fields(row, frappe.get_meta(row.reference_doctype), own_fields)
				continue
			validate_row(row)
			# Show what an empty row stands for, so it can be edited
			meta = frappe.get_meta(row.reference_doctype)
			row.list_fields = row.list_fields or ", ".join(GenericMigrator.get_list_fields(meta, row))
			row.duplicate_fields = row.duplicate_fields or "name"
			if f"{row.section}_tab" in tool_fields:
				frappe.throw(
					_("Row {0}: {1} clashes with a built-in section of the Migration Tool").format(
						row.idx, row.reference_doctype
					),
					title=_("Migration"),
				)

	def validate_iou_approvers(self):
		# SOP: the Finance user who approves an IOU cannot also approve its payment
		if self.iou_finance_1 and self.iou_finance_1 == self.iou_finance_2:
			frappe.throw(_("Finance 1 and Finance 2 must be different users."), title=_("IOU Approvers"))

		seen = set()
		for row in self.iou_proxies:
			if row.approver == row.proxy:
				frappe.throw(_("Row {0}: an approver cannot be their own proxy.").format(row.idx))
			if row.approver in seen:
				frappe.throw(_("Row {0}: {1} already has a proxy.").format(row.idx, row.approver))
			seen.add(row.approver)


def validate_payroll_cost_center(company: str, cost_center: str) -> None:
	company_of, is_group = frappe.db.get_value("Cost Center", cost_center, ["company", "is_group"]) or (
		None,
		0,
	)
	if company_of != company:
		frappe.throw(_("Cost center {0} does not belong to company {1}.").format(cost_center, company))
	if is_group:
		frappe.throw(_("Cost center {0} is a group; choose one under it.").format(cost_center))

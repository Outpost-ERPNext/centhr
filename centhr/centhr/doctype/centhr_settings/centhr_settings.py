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
		self.validate_payroll_accounts()

	def on_update(self):
		# A custom section gets its tab on the Migration Tool once it is saved
		sync_tool_fields(self)
		sync_logger_options(self)

	def validate_payroll_accounts(self):
		"""One row per company, naming records of that company payroll can be booked to."""
		seen = set()
		for row in self.payroll_cost_centers:
			if row.company in seen:
				frappe.throw(
					_("Row {0}: {1} is listed twice.").format(row.idx, row.company)
				)
			seen.add(row.company)
			validate_payroll_cost_center(row.company, row.cost_center)
			validate_payroll_channel(row.company, row.channel)
			validate_payment_account(row.company, row.payment_account)
			validate_payroll_payable_account(row.company, row.payroll_payable_account)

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


def validate_payroll_channel(company: str, channel: str | None) -> None:
	if channel and frappe.db.get_value("Channel", channel, "company") != company:
		frappe.throw(_("Channel {0} does not belong to company {1}.").format(channel, company))


def validate_payment_account(company: str, account: str | None) -> None:
	if account and get_ledger(company, account).account_type not in ("Bank", "Cash"):
		frappe.throw(_("Payment account {0} is not a bank or cash account.").format(account))


def validate_payroll_payable_account(company: str, account: str | None) -> None:
	"""HRMS submits a payroll entry only with an account of type Payable."""
	if not account:
		return
	ledger = get_ledger(company, account)
	if ledger.account_type != "Payable":
		frappe.throw(_("Set the account type of payroll payable account {0} to Payable.").format(account))
	if ledger.account_currency != frappe.get_cached_value("Company", company, "default_currency"):
		frappe.throw(_("Payroll payable account {0} is not in the currency of {1}.").format(account, company))


def get_ledger(company: str, account: str) -> frappe._dict:
	ledger = frappe.db.get_value(
		"Account", account, ["company", "is_group", "account_type", "account_currency"], as_dict=True
	)
	if not ledger or ledger.company != company:
		frappe.throw(_("Account {0} does not belong to company {1}.").format(account, company))
	if ledger.is_group:
		frappe.throw(_("Account {0} is a group; choose one under it.").format(account))
	return ledger

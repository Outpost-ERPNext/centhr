# Copyright (c) 2026, Outpost Work LLP and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

QUARTER_MONTHS = [1, 4, 7, 10]
NO_DEADLINE = "No deadline"
DAY_OF_MONTH_RULE = "Day of month"
WORKING_DAYS_RULE = "Working days after cycle end"


class StatutoryObligation(Document):
	def validate(self):
		self.set_accounts()
		self.validate_accounts()
		self.validate_schedule()
		self.due_month_list()

	def set_accounts(self):
		"""An obligation saved with only the primary account, as before it could have several, gets
		it as its first account. The primary account is always the first one."""
		if not self.accounts and self.liability_account:
			self.append("accounts", {"account": self.liability_account})
		if not self.accounts:
			frappe.throw(_("Add the liability account that payroll credits for {0}.").format(self.obligation_name))
		self.liability_account = self.accounts[0].account

	def validate_accounts(self):
		seen = set()
		for row in self.accounts:
			if row.account in seen:
				frappe.throw(_("Liability account {0} is listed twice.").format(row.account))
			seen.add(row.account)
			self.check_company(row.account, _("Liability Account"))
			# A payment request debits it without a party, which ERPNext refuses for party accounts
			if frappe.db.get_value("Account", row.account, "account_type") in ("Payable", "Receivable"):
				frappe.throw(
					_("{0} is a party account. Use a plain liability account, such as the pension or tax payable account.").format(
						row.account
					)
				)
		if self.payment_account:
			self.check_company(self.payment_account, _("Payment Account"))

	def check_company(self, account: str, label: str):
		if frappe.db.get_value("Account", account, "company") != self.company:
			frappe.throw(_("{0} {1} does not belong to company {2}.").format(label, account, self.company))

	def validate_schedule(self):
		if self.frequency != "Monthly":
			self.due_rule = DAY_OF_MONTH_RULE
		if self.uses_working_days():
			if (self.working_days or 0) < 1:
				frappe.throw(
					_("Set how many working days after the pay cycle {0} falls due.").format(self.obligation_name)
				)
		elif self.frequency != NO_DEADLINE and not self.due_day:
			frappe.throw(_("Set the day of the month {0} falls due.").format(self.obligation_name))

	def uses_working_days(self) -> bool:
		return self.frequency == "Monthly" and self.due_rule == WORKING_DAYS_RULE

	def account_list(self) -> list[str]:
		return [row.account for row in self.accounts] or [self.liability_account]

	def due_month_list(self) -> list[int]:
		"""The months it falls due; empty for monthly obligations and those without a deadline."""
		if self.frequency in ("Monthly", NO_DEADLINE):
			return []
		try:
			months = sorted({int(m) for m in (self.due_months or "").replace(" ", "").split(",") if m})
		except ValueError:
			frappe.throw(_("Due Months must be month numbers separated by commas, e.g. 3,12."))
		if not months and self.frequency == "Quarterly":
			return QUARTER_MONTHS
		if not months or any(m < 1 or m > 12 for m in months):
			frappe.throw(_("Set the months {0} falls due, e.g. 3,12.").format(self.obligation_name))
		return months

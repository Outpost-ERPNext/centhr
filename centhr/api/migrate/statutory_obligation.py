# Copyright (c) 2026, Outpost Work LLP and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint

from centhr.api.migrate.base import SAVEPOINT, Migrator
from centhr.api.migrate.client import MigrationError

MONTHS = {
	month: number
	for number, month in enumerate(
		(
			"January",
			"February",
			"March",
			"April",
			"May",
			"June",
			"July",
			"August",
			"September",
			"October",
			"November",
			"December",
		),
		start=1,
	)
}
LAST_DAY = 31


class StatutoryObligationMigrator(Migrator):
	"""The obligations of the Compliance tab, with their accounts and deadlines. The CentHR site keeps
	them in Statutory Compliance Config."""

	doctype = "Statutory Obligation"
	remote_doctype = "Statutory Compliance Config"
	list_fields = ("compliance_name", "company", "deadline_type", "due_month")
	duplicate_fields = ("obligation_name", "company")
	title_field = "compliance_name"
	# Each company has its own site, and an obligation there may have no company
	filter_by_company = False

	def get_existing_names(self, rows: list[dict]) -> dict[str, str]:
		"""The list has no accounts, so one that is here under another name shows when it is migrated."""
		here = dict(
			frappe.get_all(
				self.doctype, filters={"company": self.company}, fields=["obligation_name", "name"], as_list=True
			)
		)
		return {
			row["name"]: here[row["compliance_name"]] for row in rows if row.get("compliance_name") in here
		}

	def prepare(self, remote: dict) -> dict:
		if remote.get("company") and remote["company"] != self.company:
			raise MigrationError(_("It belongs to {0}.").format(remote["company"]))
		accounts = [self.get_account(row.get("account")) for row in remote.get("accounts") or []]
		if not accounts:
			raise MigrationError(_("It has no liability account on the CentHR site."))
		return {
			"obligation_name": remote.get("compliance_name"),
			"company": self.company,
			"accounts": [{"account": account} for account in dict.fromkeys(accounts)],
			**get_schedule(remote),
		}

	def get_account(self, remote_account: str) -> str:
		account = self.get_local_link("Account", remote_account)
		if not account:
			raise MigrationError(
				_("Account {0} does not exist on this site. Migrate it first.").format(remote_account)
			)
		return account

	def find_existing(self, values: dict) -> str | None:
		"""One of that name, or one that has its first account already: two would count it twice."""
		return super().find_existing(values) or frappe.db.get_value(
			self.doctype,
			{"company": self.company, "liability_account": values["accounts"][0]["account"]},
			"name",
		)

	def create(self, values: dict):
		"""The name has the company in it here, so it is not the one of the CentHR site."""
		frappe.db.savepoint(SAVEPOINT)
		try:
			return frappe.get_doc({"doctype": self.doctype, **values}).insert(ignore_permissions=True)
		except Exception:
			frappe.db.rollback(save_point=SAVEPOINT)
			raise


def get_schedule(remote: dict) -> dict:
	"""The deadline rule in the terms of this site; older records name the monthly rule in the type."""
	kind = remote.get("deadline_type") or "Monthly"
	if kind.startswith("Monthly"):
		if "Working Days" in f"{kind} {remote.get('monthly_sub_type') or ''}":
			return {
				"frequency": "Monthly",
				"due_rule": "Working days after cycle end",
				"working_days": cint(remote.get("relative_days")) or 7,
			}
		day = cint(remote.get("deadline_day")) or LAST_DAY
		return {"frequency": "Monthly", "due_rule": "Day of month", "due_day": day}
	if kind == "Quarterly":
		return {"frequency": "Quarterly", "due_months": "3,6,9,12", "due_day": LAST_DAY}
	if kind == "Bi-Annually":
		months = {MONTHS[remote.get("due_month") or "July"], MONTHS[remote.get("due_month_2") or "December"]}
		return {
			"frequency": "Bi-Annually",
			"due_months": ",".join(map(str, sorted(months))),
			"due_day": LAST_DAY,
		}
	if kind in ("Annually", "Yearly"):
		month = MONTHS[remote.get("due_month") or "March"]
		return {"frequency": "Yearly", "due_months": str(month), "due_day": LAST_DAY}
	return {"frequency": "No deadline"}


def migrate(company: str, name: str) -> frappe._dict:
	return StatutoryObligationMigrator(company).migrate(name)

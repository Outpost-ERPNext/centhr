"""Statutory components that payroll books to a liability account but no obligation tracks, such as a
pension or a levy nobody set up. The Compliance tab lists them with a suggested name and deadline."""

import re

import frappe
from frappe import _

from centhr.payroll_dashboard.scope import Scope

# Nigerian statutory payments and when each usually falls due. HR can change it afterwards. Matched as
# whole words, as ITF is also part of NSITF; the first match wins.
USUAL_SCHEDULES = [
	(r"nsitf", {"frequency": "Yearly", "due_months": "3", "due_day": 31}),
	(r"itf", {"frequency": "Yearly", "due_months": "3", "due_day": 31}),
	(r"pension", {"frequency": "Monthly", "due_rule": "Day of month", "due_day": 7}),
	(r"nhf|housing fund", {"frequency": "Monthly", "due_rule": "Day of month", "due_day": 30}),
	(r"nhis|health insurance", {"frequency": "Quarterly", "due_months": "3,6,9,12", "due_day": 31}),
	(r"leave allowance", {"frequency": "Bi-Annually", "due_months": "7,12", "due_day": 31}),
	(r"bonus", {"frequency": "Yearly", "due_months": "12", "due_day": 31}),
	(r"paye|payee|tax", {"frequency": "Monthly", "due_rule": "Day of month", "due_day": 10}),
]
OTHER_SCHEDULE = {"frequency": "No deadline"}


def get_untracked(scope: Scope) -> list[dict]:
	"""The liability accounts the company's salary components are booked to that no obligation has,
	each with its components and a suggested obligation."""
	if not scope.company or not frappe.has_permission("Statutory Obligation", "read"):
		return []
	components: dict[str, set] = {}
	for row in frappe.get_all(
		"Salary Component Account",
		filters={"parenttype": "Salary Component", "company": scope.company},
		fields=["parent", "account", "liability_account"],
	):
		# A deduction is booked to its account, an employer contribution to its liability account
		for account in (row.account, row.liability_account):
			if account:
				components.setdefault(account, set()).add(row.parent)
	accounts = frappe.get_all(
		"Account",
		filters={
			"name": ["in", list(components) or [""]],
			"root_type": "Liability",
			# A payment request debits the account without a party, which a party account refuses
			"account_type": ["not in", ["Payable", "Receivable"]],
			"is_group": 0,
			"disabled": 0,
		},
		pluck="name",
	)
	tracked = get_tracked_accounts(scope.company)
	taken = set(frappe.get_all("Statutory Obligation", filters={"company": scope.company}, pluck="obligation_name"))
	found = []
	for account in sorted(set(accounts) - tracked):
		names = active_components(components[account])
		if not names:
			continue
		suggestion = suggest(names, account, scope.company)
		if suggestion["obligation_name"] in taken:
			# Employee and employer pension may be one component on two accounts
			suggestion["obligation_name"] = f"{suggestion['obligation_name']} ({account})"
		taken.add(suggestion["obligation_name"])
		found.append(
			{
				"account": account,
				"components": names,
				"suggestion": suggestion,
			}
		)
	return found


def get_tracked_accounts(company: str) -> set[str]:
	"""Accounts of every obligation, disabled ones too: those were left out on purpose."""
	obligations = frappe.get_all("Statutory Obligation", filters={"company": company}, pluck="name")
	return set(
		frappe.get_all(
			"Statutory Obligation Account",
			filters={"parenttype": "Statutory Obligation", "parent": ["in", obligations or [""]]},
			pluck="account",
		)
	)


def active_components(names: set[str]) -> list[str]:
	return frappe.get_all(
		"Salary Component", filters={"name": ["in", list(names)], "disabled": 0}, pluck="name", order_by="name asc"
	)


def suggest(components: list[str], account: str, company: str) -> dict:
	"""An obligation for the account, named after its shortest component, due when that kind usually is."""
	text = " ".join([*components, account]).lower()
	schedule = next(
		(values for pattern, values in USUAL_SCHEDULES if re.search(rf"\b({pattern})\b", text)), OTHER_SCHEDULE
	)
	return {
		"obligation_name": min(components, key=len),
		"company": company,
		"liability_account": account,
		"accounts": [account],
		"disabled": 0,
		**schedule,
	}


def set_up(scope: Scope, accounts: list[str]) -> list[str]:
	"""Creates the suggested obligation of each account. The user's rights on Statutory Obligation apply."""
	if not scope.company:
		frappe.throw(_("Choose a company to set up its obligations."))
	created = []
	for row in get_untracked(scope):
		if row["account"] not in accounts:
			continue
		suggestion = {**row["suggestion"], "accounts": [{"account": row["account"]}]}
		created.append(frappe.get_doc({"doctype": "Statutory Obligation", **suggestion}).insert().name)
	return created

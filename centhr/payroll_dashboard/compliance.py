"""Compliance tab: statutory obligations accrued in the cycle, what was remitted, and payment deadlines.

An obligation can have several liability accounts. Its payable is what the period's payroll accrual
journals credited to them, whatever date they were posted on, plus what anything else credited to
them in the period. The payroll accrual journals of another period are left out, even when they were
posted in this one. Its remittances are the debits of the period outside payroll accrual journals."""

import calendar
from datetime import date

import frappe
from frappe import _
from frappe.utils import add_days, add_months, flt, getdate, today
from frappe.utils.xlsxutils import build_xlsx_response

from centhr.api.payroll_run import PAYOUT_VOUCHER_TYPES
from centhr.centhr.doctype.statutory_obligation.statutory_obligation import NO_DEADLINE, WORKING_DAYS_RULE
from centhr.payroll_dashboard import payment_request
from centhr.payroll_dashboard.scope import SLIP_FIELDS, Scope
from centhr.payroll_dashboard.untracked_obligations import get_untracked

DUE_SOON_DAYS = 7
OPEN_STATES = (payment_request.PENDING, payment_request.APPROVED)
OBLIGATION_FIELDS = [
	"name",
	"obligation_name",
	"company",
	"liability_account",
	"payment_account",
	"frequency",
	"due_rule",
	"working_days",
	"due_day",
	"due_months",
]


def get_compliance(scope: Scope) -> dict:
	if not frappe.has_permission("GL Entry", "read"):
		return {"no_access": True, "obligations": []}
	obligations = frappe.get_list(
		"Statutory Obligation",
		filters={**scope.company_filter, "disabled": 0},
		fields=OBLIGATION_FIELDS,
		order_by="obligation_name asc",
	)
	accounts = get_accounts([o.name for o in obligations])
	# The payroll journals of the period, once per company
	journals: dict[str, set] = {}
	rows = []
	for obligation in obligations:
		obligation.accounts = accounts.get(obligation.name) or [obligation.liability_account]
		if obligation.company not in journals:
			journals[obligation.company] = payroll_journals(obligation.company, scope)
		rows.append({**summarize(obligation, scope, journals[obligation.company]), "saved": True})
	for account in get_untracked(scope):
		# Payroll owes these too, so they are listed before anyone sets them up
		if scope.company not in journals:
			journals[scope.company] = payroll_journals(scope.company, scope)
		rows.append({**summarize(as_suggestion(account), scope, journals[scope.company]), "saved": False})
	return {
		"obligations": sorted(rows, key=lambda row: row["obligation_name"].lower()),
		"can_set_up": bool(frappe.has_permission("Statutory Obligation", "create")),
	}


def as_suggestion(untracked: dict) -> frappe._dict:
	"""An account without an obligation in the shape `summarize` takes, named after the account."""
	suggestion = untracked["suggestion"]
	return frappe._dict(
		{field: suggestion.get(field) for field in OBLIGATION_FIELDS},
		name=untracked["account"],
		accounts=[untracked["account"]],
	)


def get_obligation(name: str, scope: Scope):
	"""The obligation, or the suggested one when `name` is a liability account that has none yet."""
	if frappe.db.exists("Statutory Obligation", name):
		return frappe.get_doc("Statutory Obligation", name)
	company = frappe.db.get_value("Account", name, "company")
	found = next(
		(
			row
			for row in get_untracked(Scope(company, scope.from_date, scope.to_date))
			if row["account"] == name
		),
		None,
	)
	if not found:
		frappe.throw(_("{0} is not a statutory obligation.").format(name), frappe.DoesNotExistError)
	return frappe.get_doc(
		{
			"doctype": "Statutory Obligation",
			**found["suggestion"],
			"name": name,
			"accounts": [{"account": name}],
		}
	)


def get_accounts(obligations: list[str]) -> dict[str, list[str]]:
	"""Obligation -> its liability accounts, the primary one first."""
	accounts: dict[str, list[str]] = {}
	if not obligations:
		return accounts
	for row in frappe.get_all(
		"Statutory Obligation Account",
		filters={"parenttype": "Statutory Obligation", "parent": ["in", obligations]},
		fields=["parent", "account"],
		order_by="idx asc",
	):
		accounts.setdefault(row.parent, []).append(row.account)
	return accounts


def as_summary(doc) -> frappe._dict:
	"""An obligation document in the shape `summarize` takes."""
	return frappe._dict({field: doc.get(field) for field in OBLIGATION_FIELDS}, accounts=doc.account_list())


def payroll_journals(company: str, scope: Scope) -> set[str]:
	"""The accrual journal entries of the period's payroll: those of its submitted salary slips, and
	those that reference its payroll entries. Payroll of another period is left out, even when its
	journal was posted in this one."""
	ending = {"company": company, "docstatus": 1, **scope.ending_filter}
	journals = set(
		frappe.get_all(
			"Salary Slip", filters={**ending, "journal_entry": ["is", "set"]}, pluck="journal_entry"
		)
	)
	entries = frappe.get_all("Payroll Entry", filters=ending, pluck="name")
	if entries:
		journals.update(
			frappe.get_all(
				"Journal Entry Account",
				filters={
					"reference_type": "Payroll Entry",
					"reference_name": ["in", entries],
					"docstatus": 1,
				},
				pluck="parent",
			)
		)
	return journals


def payroll_accruals(names: set[str]) -> set[str]:
	"""Those of the journal entries that accrue payroll, of whichever period: a salary slip's accrual,
	or one that references a payroll entry without paying it out."""
	if not names:
		return set()
	names = list(names)
	accruals = set(
		frappe.get_all(
			"Salary Slip", filters={"journal_entry": ["in", names], "docstatus": 1}, pluck="journal_entry"
		)
	)
	accruals.update(
		frappe.get_all(
			"Journal Entry",
			filters=[
				["name", "in", names],
				["voucher_type", "not in", PAYOUT_VOUCHER_TYPES],
				["Journal Entry Account", "reference_type", "=", "Payroll Entry"],
			],
			pluck="name",
			distinct=True,
		)
	)
	return accruals


def get_entries(accounts: list[str], scope: Scope, journals: set[str]) -> list:
	"""GL entries on the accounts posted in the period, and those of the payroll journals whenever
	they were posted. A payroll accrual of another period posted in this one is left out: it counts
	in its own period. Each entry is counted once."""
	fields = ["name", "account", "voucher_type", "voucher_no", "debit", "credit", "posting_date"]
	base = {"account": ["in", accounts], "is_cancelled": 0}
	entries = {
		e.name: e
		for e in frappe.get_all(
			"GL Entry",
			filters={**base, "posting_date": ["between", [scope.from_date, scope.to_date]]},
			fields=fields,
		)
	}
	others = payroll_accruals(
		{e.voucher_no for e in entries.values() if e.voucher_type == "Journal Entry"} - journals
	)
	if others:
		entries = {
			name: e
			for name, e in entries.items()
			if not (e.voucher_type == "Journal Entry" and e.voucher_no in others)
		}
	if journals:
		for e in frappe.get_all(
			"GL Entry",
			filters={**base, "voucher_type": "Journal Entry", "voucher_no": ["in", list(journals)]},
			fields=fields,
		):
			entries[e.name] = e
	return sorted(entries.values(), key=lambda e: (e.posting_date, e.name))


def summarize(obligation, scope: Scope, journals: set[str] | None = None) -> dict:
	accounts = obligation.get("accounts") or [obligation.liability_account]
	if journals is None:
		journals = payroll_journals(obligation.company, scope)
	accrued, paid = [], []
	for entry in get_entries(accounts, scope, journals):
		entry.payroll = entry.voucher_type == "Journal Entry" and entry.voucher_no in journals
		if entry.payroll:
			# A payroll journal accrues; a debit in it, such as an adjustment, reduces what it accrued
			accrued.append(frappe._dict(entry, amount=flt(entry.credit) - flt(entry.debit)))
			continue
		if flt(entry.credit):
			accrued.append(frappe._dict(entry, amount=flt(entry.credit)))
		if flt(entry.debit):
			paid.append(frappe._dict(entry, amount=flt(entry.debit)))

	by_account = {account: {"account": account, "payable": 0.0, "remitted": 0.0} for account in accounts}
	for entry in accrued:
		by_account[entry.account]["payable"] += entry.amount
	for entry in paid:
		by_account[entry.account]["remitted"] += entry.amount
	for row in by_account.values():
		row["balance"] = flt(row["payable"] - row["remitted"], 2)

	payable = flt(sum(e.amount for e in accrued), 2)
	remitted = flt(sum(e.amount for e in paid), 2)
	balance = flt(payable - remitted, 2)
	deadline = next_deadline(obligation, scope.to_date)
	requests = payment_request.get_requests("Statutory", [obligation.name])
	return {
		**obligation,
		"accounts": accounts,
		"account_balances": list(by_account.values()),
		"currency": frappe.get_cached_value("Company", obligation.company, "default_currency"),
		"payable": payable,
		"remitted": remitted,
		"balance": balance,
		"accruals": vouchers(accrued),
		"payments": vouchers(paid),
		"deadline": deadline,
		# Negative once the deadline has passed; none for an obligation without a deadline
		"days_left": (deadline - getdate(today())).days if deadline else None,
		"status": deadline_status(balance, deadline),
		"requests": requests,
		"pay_from": obligation.payment_account
		or next((r.payment_account for r in requests if r.payment_account), None)
		or frappe.get_cached_value("Company", obligation.company, "default_bank_account"),
		# One request at a time: a pending or approved one has to be paid or rejected first
		"open_request": next((r.name for r in requests if r.status in OPEN_STATES), None),
	}


def vouchers(entries: list) -> list[dict]:
	"""The vouchers that accrued or remitted the obligation, with what each booked; `payroll` marks
	the payroll accrual journals."""
	amounts: dict[tuple, float] = {}
	for entry in entries:
		key = (entry.voucher_type, entry.voucher_no, entry.posting_date, entry.payroll)
		amounts[key] = amounts.get(key, 0) + entry.amount
	return [
		{
			"voucher_type": voucher_type,
			"voucher_no": voucher_no,
			"date": posting_date,
			"amount": flt(amount, 2),
			"payroll": payroll,
		}
		for (voucher_type, voucher_no, posting_date, payroll), amount in amounts.items()
		if flt(amount, 2)
	]


def next_deadline(obligation, cycle_end: date) -> date | None:
	"""Monthly obligations fall due the month after the cycle, on a day of the month or a number of
	working days after the cycle ends; others in their next due month after it."""
	if obligation.frequency == NO_DEADLINE:
		return None
	if obligation.frequency == "Monthly" and obligation.due_rule == WORKING_DAYS_RULE:
		return add_working_days(getdate(cycle_end), obligation.working_days or 7, obligation.company)
	doc = frappe.get_doc({"doctype": "Statutory Obligation", **{f: obligation.get(f) for f in OBLIGATION_FIELDS}})
	months = doc.due_month_list()
	if months and obligation.frequency == "Quarterly":
		# What payroll accrues in a quarter's last month is remitted with the next quarter
		cycle_end = getdate(add_months(getdate(cycle_end).replace(day=1), 1))
	if not months:
		return due_date(getdate(add_months(cycle_end, 1)), obligation.due_day)
	for offset in range(0, 13):
		month = getdate(add_months(cycle_end, offset))
		if month.month in months:
			candidate = due_date(month, obligation.due_day)
			if candidate >= cycle_end:
				return candidate
	return due_date(getdate(add_months(cycle_end, 12)), obligation.due_day)


def add_working_days(start: date, days: int, company: str | None = None) -> date:
	"""The day `days` working days after `start`. The company's default holiday list says which days
	are off; past the end of that list, or without one, Saturdays and Sundays are."""
	holiday_list = company and frappe.get_cached_value("Company", company, "default_holiday_list")
	holidays, covered_to = set(), None
	if holiday_list:
		covered_to = getdate(frappe.db.get_value("Holiday List", holiday_list, "to_date"))
		holidays = {
			getdate(d)
			for d in frappe.get_all(
				"Holiday",
				filters={"parent": holiday_list, "holiday_date": [">", start]},
				pluck="holiday_date",
			)
		}
	day, counted = start, 0
	while counted < days:
		day = getdate(add_days(day, 1))
		off = day in holidays if covered_to and day <= covered_to else day.weekday() >= 5
		if not off:
			counted += 1
	return day


def due_date(month: date, day: int) -> date:
	last = calendar.monthrange(month.year, month.month)[1]
	return date(month.year, month.month, min(max(day or 1, 1), last))


def deadline_status(balance: float, deadline: date | None) -> str:
	if balance <= 0:
		return "Settled"
	if not deadline:
		return "On Track"
	days_left = (deadline - getdate(today())).days
	if days_left < 0:
		return "Overdue"
	return "Due Soon" if days_left <= DUE_SOON_DAYS else "On Track"


def request_payment(
	obligation: str,
	amount: float,
	payment_account: str | None = None,
	reference: str | None = None,
	period: Scope | None = None,
	purpose: str | None = None,
	employees: list[str] | None = None,
	include_unallocated: bool = False,
) -> str:
	"""Ask Accounts to remit the obligation: a Payment Request Form that waits for approval.
	`reference` is the challan or remittance number, `period` the dates the amount was accrued in.
	With `employees`, the request carries their share of the period's liability as a schedule, and
	the amount must be that share, plus what was booked without a salary slip when
	`include_unallocated`."""
	doc = frappe.get_doc("Statutory Obligation", obligation)
	doc.check_permission("read")
	account = payment_account or doc.payment_account
	if not account:
		frappe.throw(_("Choose the bank or cash account to pay {0} from.").format(doc.obligation_name))
	schedule = None
	if employees or include_unallocated:
		if not period:
			frappe.throw(_("Choose the period the employees' amounts accrued in."))
		schedule = payment_schedule(doc.name, period, employees or [], include_unallocated)
		if abs(flt(amount) - schedule["amount"]) >= 1:
			frappe.throw(
				_("The amount {0} is not what the chosen employees owe, {1}. Open the request again.").format(
					flt(amount, 2), schedule["amount"]
				)
			)
		amount = schedule["amount"]
	if flt(amount) <= 0:
		frappe.throw(_("Nothing is outstanding for {0}.").format(doc.obligation_name))
	return payment_request.request_for_obligation(
		doc, amount, account, (reference or "").strip(), period, (purpose or "").strip() or None, schedule
	)


def payment_schedule(obligation: str, period: Scope, employees: list[str], include_unallocated: bool) -> dict:
	"""The chosen employees' share of the obligation in the period, from their salary slips; the
	amounts are read again here, never taken from the request."""
	breakdown = ObligationBreakdown(obligation, period).run()
	by_employee = {row["employee"]: row for row in breakdown["rows"]}
	unknown = [employee for employee in employees if employee not in by_employee]
	if unknown:
		frappe.throw(
			_("{0} did not contribute to {1} in this period.").format(
				", ".join(unknown), breakdown["obligation_name"]
			)
		)
	rows = [
		{
			"employee": employee,
			"employee_name": by_employee[employee]["employee_name"],
			"department": by_employee[employee]["department"],
			"amount": flt(by_employee[employee]["amount"], 2),
		}
		for employee in dict.fromkeys(employees)
	]
	unallocated = max(flt(breakdown["difference"], 2), 0) if include_unallocated else 0
	return {
		"rows": rows,
		"unallocated": unallocated,
		"amount": flt(sum(row["amount"] for row in rows) + unallocated, 2),
	}


def make_payment_entry(request) -> str:
	"""The draft bank entry of an approved request; Accounts reviews and submits it. The amount is
	split over the obligation's liability accounts, see `split_payment`."""
	obligation = frappe.get_doc("Statutory Obligation", request.statutory_obligation)
	accounts = obligation.account_list()
	lines = [[accounts[0], flt(request.amount)]]
	if len(accounts) > 1:
		lines = split_payment(obligation, request)
	entry = frappe.get_doc(
		{
			"doctype": "Journal Entry",
			"voucher_type": "Bank Entry",
			"company": obligation.company,
			"posting_date": today(),
			# ERPNext asks for both when the bank entry is submitted
			"cheque_no": request.reference or None,
			"cheque_date": today() if request.reference else None,
			"user_remark": _("{0}, payment request {1}").format(request.purpose, request.name),
			"accounts": [
				*({"account": account, "debit_in_account_currency": amount} for account, amount in lines),
				{"account": request.payment_account, "credit_in_account_currency": flt(request.amount)},
			],
		}
	)
	entry.insert()
	return entry.name


def split_payment(obligation, request) -> list[list]:
	"""[account, amount] lines that pay the request. The employees of its schedule are paid from the
	accounts their salary components book to; the rest, such as the unallocated amount or a request
	without a schedule, from the accounts up to what each still holds, see `allocate`."""
	accounts = obligation.account_list()
	paid = dict.fromkeys(accounts, 0.0)
	for account, amount in scheduled_by_account(obligation, request).items():
		paid[account] += amount
	rest = flt(flt(request.amount) - sum(paid.values()), 2)
	if rest > 0:
		balances = account_balances(obligation, request)
		# What the schedule pays from an account is no longer there for the rest
		left = {account: flt(balances.get(account)) - paid[account] for account in accounts}
		for account, amount in allocate(rest, accounts, left):
			paid[account] += amount
	lines = [[account, flt(amount, 2)] for account, amount in paid.items() if flt(amount, 2) > 0]
	# Shares rounded to the cent may miss the amount by a cent; the first line takes it
	difference = flt(flt(request.amount, 2) - sum(amount for _account, amount in lines), 2)
	if difference and lines:
		lines[0][1] = flt(lines[0][1] + difference, 2)
	return lines


def scheduled_by_account(obligation, request) -> dict[str, float]:
	"""The amounts of the request's employee schedule, by the liability account their salary
	components book to in the period's salary slips. An employee's amount is shared out as their
	components were; one whose slips no longer carry the obligation is left to the rest."""
	rows = request.get("employees") or []
	if not rows or not (request.get("period_from") and request.get("period_to")):
		return {}
	period = Scope(obligation.company, getdate(request.period_from), getdate(request.period_to))
	accounts_of = component_accounts(obligation.company, obligation.account_list())
	slips, lines = slip_lines(period, accounts_of, [row.employee for row in rows])
	shares: dict[str, dict[str, float]] = {}
	for line in lines:
		share = shares.setdefault(slips[line.parent].employee, {})
		account = booked_account(line, accounts_of)
		share[account] = share.get(account, 0) + flt(line.amount)
	paid: dict[str, float] = {}
	for row in rows:
		share = shares.get(row.employee) or {}
		total = sum(share.values())
		if not total:
			continue
		for account, amount in share.items():
			paid[account] = paid.get(account, 0) + flt(row.amount) * amount / total
	return paid


def account_balances(obligation, request) -> dict[str, float]:
	"""What each liability account still holds: for the request's period when it has one, else
	in the whole ledger."""
	accounts = obligation.account_list()
	if request.get("period_from") and request.get("period_to"):
		period = Scope(obligation.company, getdate(request.period_from), getdate(request.period_to))
		summary = summarize(as_summary(obligation), period)
		return {row["account"]: row["balance"] for row in summary["account_balances"]}
	from frappe.query_builder.functions import Sum

	gle = frappe.qb.DocType("GL Entry")
	rows = (
		frappe.qb.from_(gle)
		.select(gle.account, (Sum(gle.credit) - Sum(gle.debit)).as_("balance"))
		.where(gle.account.isin(accounts) & (gle.is_cancelled == 0))
		.groupby(gle.account)
		.run(as_dict=True)
	)
	return {row.account: flt(row.balance) for row in rows}


def allocate(amount: float, accounts: list[str], balances: dict[str, float]) -> list[list]:
	"""[account, amount] lines that pay `amount`, each account up to its balance, in the order of the
	accounts. Whatever no balance covers goes to the primary account."""
	lines, left = [], flt(amount, 2)
	for account in accounts:
		take = flt(min(left, max(flt(balances.get(account)), 0)), 2)
		if take > 0:
			lines.append([account, take])
			left = flt(left - take, 2)
	if left > 0:
		primary = next((line for line in lines if line[0] == accounts[0]), None)
		if primary:
			primary[1] = flt(primary[1] + left, 2)
		else:
			lines.insert(0, [accounts[0], left])
	return lines


def get_urgency(scope: Scope) -> dict:
	"""How many obligations are past their deadline, or within a week of it, with an amount outstanding."""
	statuses = [o["status"] for o in get_compliance(scope)["obligations"]]
	return {"overdue": statuses.count("Overdue"), "due_soon": statuses.count("Due Soon")}


def component_accounts(company: str, accounts: list[str]) -> dict[str, frappe._dict]:
	"""Salary component -> which of the accounts HRMS books it to: its account as an earning or a
	deduction, its liability account as an employer contribution. Components are found by their
	account, never by their name."""
	found = {}
	for row in frappe.get_all(
		"Salary Component Account",
		filters={"parenttype": "Salary Component", "company": company},
		or_filters=[["account", "in", accounts], ["liability_account", "in", accounts]],
		fields=["parent", "account", "liability_account"],
	):
		found[row.parent] = frappe._dict(
			account=row.account if row.account in accounts else None,
			liability_account=row.liability_account if row.liability_account in accounts else None,
		)
	return found


def booked_account(line, accounts_of: dict[str, frappe._dict]) -> str | None:
	"""The obligation account a salary slip line is booked to, if any."""
	accounts = accounts_of.get(line.salary_component) or frappe._dict()
	return accounts.liability_account if line.parentfield == "employer_contributions" else accounts.account


def slip_lines(scope: Scope, accounts_of: dict[str, frappe._dict], employees: list[str] | None = None):
	"""The period's submitted salary slips of the company, whoever may read them, and their lines
	that book to the obligation's accounts."""
	filters = {
		"company": scope.company,
		"docstatus": 1,
		**scope.ending_filter,
	}
	if employees is not None:
		filters["employee"] = ["in", employees or [""]]
	slips = {
		slip.name: slip
		for slip in frappe.get_all("Salary Slip", filters=filters, fields=[*SLIP_FIELDS, "designation"])
	}
	if not slips or not accounts_of:
		return slips, []
	lines = frappe.get_all(
		"Salary Detail",
		filters={
			"parenttype": "Salary Slip",
			"parent": ["in", list(slips)],
			"salary_component": ["in", list(accounts_of)],
		},
		fields=["parent", "parentfield", "salary_component", "amount"],
	)
	return slips, [line for line in lines if booked_account(line, accounts_of)]


class ObligationBreakdown:
	"""Who an obligation's liability of the cycle comes from: the salary components that HRMS books to
	its liability accounts, per employee, from the cycle's submitted salary slips. What the ledger
	holds beyond that was booked without a salary slip."""

	def __init__(self, obligation: str, scope: Scope):
		self.obligation = get_obligation(obligation, scope)
		self.obligation.check_permission("read")
		frappe.has_permission("GL Entry", "read", throw=True)
		self.scope = Scope(self.obligation.company, scope.from_date, scope.to_date)
		self.accounts_of = component_accounts(self.obligation.company, self.obligation.account_list())
		self.components = list(self.accounts_of)

	def run(self) -> dict:
		slips, lines = slip_lines(self.scope, self.accounts_of)
		rows = self.get_rows(slips, lines)
		# Every submitted slip explains the ledger, also those of employees the user may not see
		total = sum(flt(line.amount) for line in lines)
		shown = sum(row["amount"] for row in rows)
		summary = summarize(as_summary(self.obligation), self.scope)
		payable = summary["payable"]
		return {
			"obligation": self.obligation.name,
			"obligation_name": self.obligation.obligation_name,
			# The schedule's period: the cycle the slips and the ledger are read for
			"from_date": self.scope.from_date,
			"to_date": self.scope.to_date,
			"components": self.components,
			"rows": rows,
			"employees": len(rows),
			"total": total,
			# The part of the total from salary slips the user may not see, such as confidential ones
			"not_shown": flt(total - shown, 2),
			"payable": payable,
			# Booked to the liability accounts without a salary slip, such as a manual journal
			"difference": flt(payable - total, 2),
			# The vouchers that did so: those that accrued it outside the period's payroll journals
			"direct_entries": [v for v in summary["accruals"] if not v["payroll"]],
			"accounts": summary["accounts"],
		}

	def get_rows(self, slips: dict, lines: list) -> list[dict]:
		"""One row per contributing employee whose slips the user may see; one who was paid in more
		than one payroll run of the cycle has each of those slips listed."""
		visible = {slip.name for slip in self.scope.get_slips(["name", "docstatus"]) if slip.docstatus == 1}
		rows: dict[str, dict] = {}
		for line in lines:
			if line.parent not in visible:
				continue
			slip = slips[line.parent]
			row = rows.setdefault(
				slip.employee,
				{
					"employee": slip.employee,
					"employee_name": slip.employee_name,
					"department": slip.department,
					"designation": slip.designation,
					"salary_slips": [],
					"currency": slip.currency,
					"components": {},
					"amount": 0.0,
				},
			)
			if slip.name not in row["salary_slips"]:
				row["salary_slips"].append(slip.name)
			row["components"][line.salary_component] = row["components"].get(line.salary_component, 0) + flt(
				line.amount
			)
			row["amount"] += flt(line.amount)
		return sorted(rows.values(), key=lambda row: -row["amount"])

	def export(self) -> None:
		result = self.run()
		header = [
			"Employee ID",
			"Employee Name",
			"Designation",
			"Department",
			"Salary Slips",
			*self.components,
			"Total",
		]
		data = [
			[
				row["employee"],
				row["employee_name"],
				row["designation"],
				row["department"],
				", ".join(row["salary_slips"]),
				*[row["components"].get(component, 0) for component in self.components],
				row["amount"],
			]
			for row in result["rows"]
		]
		build_xlsx_response(
			[header, *data],
			f"{self.obligation.obligation_name} {self.scope.from_date} to {self.scope.to_date}",
		)

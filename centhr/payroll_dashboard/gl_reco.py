"""Salary Register vs GL Reco: the cycle's submitted salary slips against the accrual journal entries
that booked them, by account, by journal entry and by employee.

The register is read the way HRMS books it: earnings and deductions that count in accounts, each on
its component's account, and a deduction that recovers an employee advance on the advance's account.
The difference is the net payable, credited to payroll payable."""

from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import flt
from frappe.utils.xlsxutils import build_xlsx_response

from centhr.payroll_dashboard.scope import SLIP_FIELDS, Scope

# Below this, a difference is rounding
TOLERANCE = 1
VIEWS = ("account", "journal", "employee")
# The rows of each view, and their status field
VIEW_ROWS = {"account": ("accounts", "status"), "journal": ("journals", "status"), "employee": ("rows", "journal_status")}
# What the search box looks in, per view
SEARCH_FIELDS = {
	"account": ("account", "components"),
	"journal": ("journal_entry", "payroll_entries"),
	"employee": ("employee", "employee_name", "department", "journal_entry", "name"),
}
# (label, field) of each view's columns in the Excel export
EXPORT_COLUMNS = {
	"account": [
		("GL Account", "account"),
		("Side", "side"),
		("Salary Components", "components"),
		("Salary Register", "register"),
		("GL", "gl"),
		("Variance", "variance"),
		("Status", "status"),
	],
	"journal": [
		("Journal Entry", "journal_entry"),
		("Payroll Entry", "payroll_entries"),
		("Salary Slips", "slips"),
		("Net Pay (Register)", "register"),
		("Payroll Payable (GL)", "gl"),
		("Variance", "variance"),
		("Status", "status"),
	],
	"employee": [
		("Employee", "employee"),
		("Employee Name", "employee_name"),
		("Department", "department"),
		("Salary Slip", "name"),
		("Earnings", "gross_pay"),
		("Earnings (GL)", "journal_earnings"),
		("Earnings Variance", "earnings_variance"),
		("Deductions", "total_deduction"),
		("Deductions (GL)", "journal_deductions"),
		("Deductions Variance", "deductions_variance"),
		("Net Pay", "net_pay"),
		("Payable (GL)", "journal_net"),
		("Net Variance", "variance"),
		("Journal Entry", "journal_entry"),
		("Status", "journal_status"),
	],
}


def reconcile(scope: Scope) -> dict:
	return GLReco(scope).run()


def view_rows(result: dict, view: str, status: str | None = None, search: str | None = None) -> list[dict]:
	"""The rows of one view of the reco, of one status and holding the search text, if given."""
	if view not in VIEWS:
		frappe.throw(_("Unknown reco view {0}.").format(view))
	key, status_field = VIEW_ROWS[view]
	rows = result[key]
	if status and status != "All":
		rows = [row for row in rows if row.get(status_field) == status]
	term = (search or "").strip().lower()
	if term:
		rows = [row for row in rows if any(term in str(row.get(f) or "").lower() for f in SEARCH_FIELDS[view])]
	return rows


def export(scope: Scope, view: str, status: str | None = None, search: str | None = None) -> None:
	"""One view of the reco as an Excel sheet, with the rows the page shows."""
	frappe.has_permission("Salary Slip", "read", throw=True)
	rows = view_rows(reconcile(scope), view, status, search)
	columns = EXPORT_COLUMNS[view]
	data = [[_(label) for label, _field in columns]]
	data += [[row.get(field) for _label, field in columns] for row in rows]
	build_xlsx_response(data, f"Salary Register vs GL {scope.from_date} to {scope.to_date}")


class GLReco:
	def __init__(self, scope: Scope):
		self.scope = scope
		self.slips = [
			slip for slip in scope.get_slips([*SLIP_FIELDS, "start_date", "end_date"]) if slip.docstatus == 1
		]
		self.journals = sorted({slip.journal_entry for slip in self.slips if slip.journal_entry})
		# The books are read without per-row checks, so only for users who may read journal entries
		self.can_read_books = frappe.has_permission("Journal Entry", "read")

	def run(self) -> dict:
		lines = self.get_register_lines() if self.can_read_books else []
		gl = self.get_gl_lines() if self.can_read_books else []
		payable = self.get_payable_accounts()
		payable_accounts = set(payable.values())
		accounts = self.by_account(lines, gl, payable)
		journals = self.by_journal(lines, gl, payable_accounts)
		return {
			"summary": self.summarize(accounts, journals),
			"accounts": accounts,
			"journals": journals,
			"rows": self.by_employee(lines, gl, payable_accounts, journals),
			"journal_entries": self.journals,
			"no_access": not self.can_read_books,
		}

	# The register and the books

	def get_register_lines(self) -> list:
		"""Each slip line that HRMS books, with the account it books it to."""
		booked = [slip.name for slip in self.slips if slip.journal_entry]
		if not booked:
			return []
		lines = frappe.get_all(
			"Salary Detail",
			filters={
				"parenttype": "Salary Slip",
				"parent": ["in", booked],
				"parentfield": ["in", ["earnings", "deductions"]],
			},
			fields=[
				"parent",
				"parentfield",
				"salary_component",
				"amount",
				"additional_salary",
				"do_not_include_in_total",
				"do_not_include_in_accounts",
			],
		)
		lines = [line for line in lines if not (line.do_not_include_in_total and line.do_not_include_in_accounts)]
		slips = {slip.name: slip for slip in self.slips}
		advance_accounts = self.get_advance_accounts(lines)
		component_accounts = self.get_component_accounts()
		for line in lines:
			slip = slips[line.parent]
			line.update({"journal_entry": slip.journal_entry, "employee": slip.employee})
			line.account = advance_accounts.get(line.additional_salary) or component_accounts.get(
				(line.salary_component, slip.company)
			)
			# Debit for an earning, credit for a deduction
			line.signed = flt(line.amount) if line.parentfield == "earnings" else -flt(line.amount)
		return lines

	def get_component_accounts(self) -> dict:
		rows = frappe.get_all(
			"Salary Component Account",
			filters={"parenttype": "Salary Component"},
			fields=["parent", "company", "account"],
		)
		return {(row.parent, row.company): row.account for row in rows}

	def get_advance_accounts(self, lines: list) -> dict:
		"""HRMS credits a deduction that recovers an advance to the advance's account."""
		names = list({line.additional_salary for line in lines if line.additional_salary})
		if not names:
			return {}
		recoveries = frappe.get_all(
			"Additional Salary",
			filters={"name": ["in", names], "ref_doctype": "Employee Advance"},
			fields=["name", "ref_docname"],
		)
		advances = dict(
			frappe.get_all(
				"Employee Advance",
				filters={"name": ["in", [r.ref_docname for r in recoveries] or [""]]},
				fields=["name", "advance_account"],
				as_list=True,
			)
		)
		return {r.name: advances.get(r.ref_docname) for r in recoveries}

	def get_gl_lines(self) -> list:
		if not self.journals:
			return []
		lines = frappe.get_all(
			"Journal Entry Account",
			filters={"parent": ["in", self.journals], "docstatus": 1},
			fields=["parent", "account", "debit", "credit", "party_type", "party"],
		)
		for line in lines:
			line.signed = flt(line.debit) - flt(line.credit)
		return lines

	def get_payable_accounts(self) -> dict:
		"""Journal entry -> the payroll payable account of the run it booked."""
		entries = list({slip.payroll_entry for slip in self.slips if slip.payroll_entry and slip.journal_entry})
		accounts = dict(
			frappe.get_all(
				"Payroll Entry",
				filters={"name": ["in", entries or [""]]},
				fields=["name", "payroll_payable_account"],
				as_list=True,
			)
		)
		return {
			slip.journal_entry: accounts.get(slip.payroll_entry)
			for slip in self.slips
			if slip.journal_entry and accounts.get(slip.payroll_entry)
		}

	# The three views

	def by_account(self, lines: list, gl: list, payable: dict) -> list[dict]:
		"""Per account: what the register says it should hold against what the journals booked. Net
		pay is the register's side of payroll payable."""
		register = defaultdict(float)
		components = defaultdict(set)
		for line in lines:
			key = line.account or _("No account for {0}").format(line.salary_component)
			register[key] += line.signed
			components[key].add(line.salary_component)
			# What is left of the line once booked is owed to the employee
			if payable.get(line.journal_entry):
				register[payable[line.journal_entry]] -= line.signed
				components[payable[line.journal_entry]].add(_("Net pay"))

		booked = defaultdict(float)
		for line in gl:
			booked[line.account] += line.signed

		rows = []
		for account in set(register) | set(booked):
			expected, actual = register.get(account, 0.0), booked.get(account, 0.0)
			# Shown as positive amounts on the side the account sits on
			side = "Debit" if (expected or actual) >= 0 else "Credit"
			sign = 1 if side == "Debit" else -1
			rows.append(
				{
					"account": account,
					"side": side,
					"components": ", ".join(sorted(components.get(account, []))),
					"register": flt(expected * sign, 2),
					"gl": flt(actual * sign, 2),
					"variance": flt((actual - expected) * sign, 2),
					"status": status(account in register, account in booked, actual - expected),
				}
			)
		return sorted(rows, key=lambda row: (row["side"] != "Debit", row["account"]))

	def by_journal(self, lines: list, gl: list, payable_accounts: set) -> list[dict]:
		"""Per accrual journal entry: the net pay of its slips against what it credited to payroll payable."""
		net = defaultdict(float)
		for line in lines:
			net[line.journal_entry] += line.signed
		credited = defaultdict(float)
		for line in gl:
			if line.account in payable_accounts:
				credited[line.parent] -= line.signed
		slips = defaultdict(list)
		for slip in self.slips:
			if slip.journal_entry:
				slips[slip.journal_entry].append(slip)
		rows = []
		for journal in self.journals:
			variance = flt(credited[journal] - net[journal], 2)
			rows.append(
				{
					"journal_entry": journal,
					"payroll_entries": ", ".join(sorted({s.payroll_entry for s in slips[journal] if s.payroll_entry})),
					"slips": len(slips[journal]),
					"register": flt(net[journal], 2),
					"gl": flt(credited[journal], 2),
					"variance": variance,
					"status": "Matched" if abs(variance) < TOLERANCE else "Variance",
					"employee_wise": any(
						line.parent == journal and line.account in payable_accounts and line.party_type == "Employee"
						for line in gl
					),
				}
			)
		return rows

	def by_employee(self, lines: list, gl: list, payable_accounts: set, journals: list) -> list[dict]:
		"""Per slip. A journal booked per employee is compared employee by employee; one booked in a
		single line for the run can only be checked as a whole, so its slips share its status.

		Earnings and deductions are compared too, on the accounts the journal books with the
		employee as party. HRMS names the party only on party accounts, so expense lines usually
		have none; where the journal has no such line for a side, that side is not compared."""
		net = defaultdict(float)
		for line in lines:
			net[(line.journal_entry, line.employee)] += line.signed
		credited = defaultdict(float)
		# (journal, account) booked with an employee as party, outside payroll payable
		party_accounts = set()
		booked = {"earnings": defaultdict(float), "deductions": defaultdict(float)}
		for line in gl:
			if line.party_type != "Employee" or not line.party:
				continue
			if line.account in payable_accounts:
				credited[(line.parent, line.party)] -= line.signed
				continue
			party_accounts.add((line.parent, line.account))
			booked["earnings"][(line.parent, line.party)] += flt(line.debit)
			booked["deductions"][(line.parent, line.party)] += flt(line.credit)
		register = {"earnings": defaultdict(float), "deductions": defaultdict(float)}
		compared = {"earnings": set(), "deductions": set()}
		for line in lines:
			if (line.journal_entry, line.account) in party_accounts:
				register[line.parentfield][(line.journal_entry, line.employee)] += flt(line.amount)
				compared[line.parentfield].add(line.journal_entry)
		for side in ("earnings", "deductions"):
			compared[side].update(journal for (journal, _party), amount in booked[side].items() if amount)
		journal_status = {j["journal_entry"]: j for j in journals}

		rows = []
		for slip in self.slips:
			row = dict(slip)
			journal = journal_status.get(slip.journal_entry)
			row.update(
				journal_earnings=None, earnings_variance=None, journal_deductions=None, deductions_variance=None
			)
			if not slip.journal_entry:
				row.update(journal_net=None, variance=None, journal_status="Missing JV")
			elif journal and journal["employee_wise"]:
				key = (slip.journal_entry, slip.employee)
				variance = flt(credited[key] - net[key], 2)
				variances = [variance]
				for side in ("earnings", "deductions"):
					if slip.journal_entry in compared[side]:
						side_variance = flt(booked[side][key] - register[side][key], 2)
						row[f"journal_{side}"] = booked[side][key]
						row[f"{side}_variance"] = side_variance
						variances.append(side_variance)
				row.update(
					journal_net=credited[key],
					variance=variance,
					journal_status="Matched" if all(abs(v) < TOLERANCE for v in variances) else "Variance",
				)
			else:
				matched = bool(journal) and journal["status"] == "Matched"
				row.update(journal_net=None, variance=None, journal_status="Matched" if matched else "JV variance")
			rows.append(row)
		return rows

	def summarize(self, accounts: list, journals: list) -> dict:
		def total(side: str, field: str) -> float:
			return flt(sum(row[field] for row in accounts if row["side"] == side), 2)

		return {
			"register_debit": total("Debit", "register"),
			"gl_debit": total("Debit", "gl"),
			"debit_variance": flt(total("Debit", "gl") - total("Debit", "register"), 2),
			"register_credit": total("Credit", "register"),
			"gl_credit": total("Credit", "gl"),
			"credit_variance": flt(total("Credit", "gl") - total("Credit", "register"), 2),
			"journals": len(journals),
			"matched_journals": sum(j["status"] == "Matched" for j in journals),
			"accounts_with_variance": sum(row["status"] != "Matched" for row in accounts),
			"missing": sum(1 for slip in self.slips if not slip.journal_entry),
		}


def status(in_register: bool, in_books: bool, difference: float) -> str:
	if not in_books:
		return "Not in GL"
	if not in_register:
		return "Only in GL"
	return "Matched" if abs(difference) < TOLERANCE else "Variance"

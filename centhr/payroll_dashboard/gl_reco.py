"""Salary Register vs GL Reco: the cycle's salary slips against the accrual journal entries that booked
them, by account, by journal entry and by employee. Draft slips are in it too, as not booked yet.
A variance is register less journal, so what is not booked is positive.

The register is read the way HRMS books it: earnings and deductions that count in accounts, each on
its component's account, and a deduction that recovers an employee advance on the advance's account.
The difference is the net payable, credited to payroll payable."""

from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import flt
from frappe.utils.xlsxutils import build_xlsx_response

from centhr.api.payroll_run import PAYOUT_VOUCHER_TYPES
from centhr.payroll_dashboard.scope import SLIP_FIELDS, Scope

# Below this, a difference is rounding
TOLERANCE = 1
VIEWS = ("account", "journal", "employee")
# The rows of each view, and their status field
VIEW_ROWS = {"account": ("accounts", "status"), "journal": ("journals", "status"), "employee": ("rows", "journal_status")}
# The Payroll Dashboard's names for the statuses of the employee view
PAGE_STATUSES = {"Confirmed": {"Matched"}, "Discrepancy": {"Variance", "JV variance"}}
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
		("Earnings", "earnings"),
		("Earnings (GL)", "journal_earnings"),
		("Earnings Variance", "earnings_variance"),
		("Deductions", "deductions"),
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
		wanted = PAGE_STATUSES.get(status, {status})
		rows = [row for row in rows if row.get(status_field) in wanted]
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
		self.slips = scope.get_slips([*SLIP_FIELDS, "start_date", "end_date"])
		self.find_journals()
		self.journals = sorted({slip.journal_entry for slip in self.slips if slip.journal_entry})
		# The books are read without per-row checks, so only for users who may read journal entries
		self.can_read_books = frappe.has_permission("Journal Entry", "read")

	def run(self) -> dict:
		every_line = self.get_register_lines() if self.can_read_books else []
		lines = [line for line in every_line if line.journal_entry]
		gl = self.get_gl_lines() if self.can_read_books else []
		payable = self.get_payable_accounts()
		payable_accounts = set(payable.values())
		accounts = self.by_account(lines, gl, payable)
		journals = self.by_journal(lines, gl, payable_accounts)
		rows = self.by_employee(every_line, gl, payable_accounts, journals)
		return {
			"summary": self.summarize(accounts, journals, rows, lines, gl, payable_accounts),
			"accounts": accounts,
			"journals": journals,
			"rows": rows,
			"journal_entries": self.journals,
			"no_access": not self.can_read_books,
		}

	def find_journals(self) -> None:
		"""A slip without a link to its journal, as imported payroll has, is booked by the accrual of its
		payroll entry if there is one."""
		for slip in self.slips:
			if slip.docstatus != 1:
				slip.journal_entry = None
		unlinked = [slip for slip in self.slips if slip.docstatus == 1 and not slip.journal_entry and slip.payroll_entry]
		if not unlinked:
			return
		# HRMS books the slips of an entry in more than one accrual when they are submitted apart. With
		# one of them linked, a slip without a link was really left out
		linked = {slip.payroll_entry for slip in self.slips if slip.journal_entry}
		entries = {slip.payroll_entry for slip in unlinked} - linked
		rows = frappe.get_all(
			"Journal Entry",
			filters=[
				["Journal Entry Account", "reference_type", "=", "Payroll Entry"],
				["Journal Entry Account", "reference_name", "in", list(entries) or [""]],
				["docstatus", "=", 1],
				["voucher_type", "not in", PAYOUT_VOUCHER_TYPES],
				["user_remark", "like", "%Accrual Journal Entry%"],
			],
			fields=["name", "`tabJournal Entry Account`.reference_name as payroll_entry"],
		)
		journal_of = {row.payroll_entry: row.name for row in rows}
		for slip in unlinked:
			slip.journal_entry = journal_of.get(slip.payroll_entry)

	# The register and the books

	def get_register_lines(self) -> list:
		"""Each slip line that HRMS books, or will book, with the account it books it to."""
		if not self.slips:
			return []
		lines = frappe.get_all(
			"Salary Detail",
			filters={
				"parenttype": "Salary Slip",
				"parent": ["in", [slip.name for slip in self.slips]],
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
					"variance": flt((expected - actual) * sign, 2),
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
			variance = flt(net[journal] - credited[journal], 2)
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
		"""Per slip: its earnings, deductions and net pay against what its journal booked for it.

		HRMS names the employee only on party accounts, and books the rest in one line per account. A
		figure the journal does not name the employee for is checked for the journal as a whole: when the
		journal booked all of it, it booked this slip's part; when not, nobody can say whose part is off.
		A slip without a journal, such as a draft, has nothing booked for it."""
		register = defaultdict(float)
		for line in lines:
			register[(line.parent, line.parentfield)] += flt(line.amount)
		booked = EmployeeBookings(lines, gl, payable_accounts)
		whole = JournalSides(lines, gl, payable_accounts)
		net_of = {row["journal_entry"]: row for row in journals}

		rows = []
		for slip in self.slips:
			row = dict(slip)
			if self.can_read_books:
				row["earnings"] = flt(register[(slip.name, "earnings")], 2)
				row["deductions"] = flt(register[(slip.name, "deductions")], 2)
			else:
				row.update(earnings=flt(slip.gross_pay, 2), deductions=flt(slip.total_deduction, 2))
			net = flt(row["earnings"] - row["deductions"], 2)
			expected = {"earnings": row["earnings"], "deductions": row["deductions"], "net": net}
			journal = net_of.get(slip.journal_entry)
			if not slip.journal_entry:
				found = {side: 0.0 for side in expected}
				row["journal_status"] = "Missing JV"
			elif not self.can_read_books:
				found = dict.fromkeys(expected)
				row["journal_status"] = "Not checked"
			else:
				found = {
					side: booked.part_of(side, slip.journal_entry, slip.employee, amount, whole)
					for side, amount in expected.items()
				}
				if journal and not journal["employee_wise"]:
					found["net"] = net if journal["status"] == "Matched" else None
				row["journal_status"] = self.employee_status(expected, found, journal)
			for side, amount in found.items():
				row[f"journal_{side}"] = amount
			row["earnings_variance"] = difference(row["earnings"], found["earnings"])
			row["deductions_variance"] = difference(row["deductions"], found["deductions"])
			row["variance"] = difference(net, found["net"])
			rows.append(row)
		return rows

	@staticmethod
	def employee_status(expected: dict, found: dict, journal: dict | None) -> str:
		if any(amount is not None and abs(expected[side] - amount) >= TOLERANCE for side, amount in found.items()):
			return "Variance"
		# The journal as a whole is off, and does not say for whom
		return "JV variance" if not journal or None in found.values() else "Matched"

	def summarize(self, accounts: list, journals: list, rows: list, lines: list, gl: list, payable_accounts: set) -> dict:
		def total(side: str, field: str) -> float:
			return flt(sum(row[field] for row in accounts if row["side"] == side), 2)

		whole = JournalSides(lines, gl, payable_accounts)
		sides = {}
		for side in ("earnings", "deductions"):
			register = flt(sum(row[side] for row in rows), 2)
			booked = flt(sum(whole.booked[side].values()), 2)
			sides.update(
				{f"register_{side}": register, f"gl_{side}": booked, f"{side}_variance": flt(register - booked, 2)}
			)
		return {
			**sides,
			"employees": len({row["employee"] for row in rows}),
			"register_debit": total("Debit", "register"),
			"gl_debit": total("Debit", "gl"),
			"debit_variance": flt(total("Debit", "register") - total("Debit", "gl"), 2),
			"register_credit": total("Credit", "register"),
			"gl_credit": total("Credit", "gl"),
			"credit_variance": flt(total("Credit", "register") - total("Credit", "gl"), 2),
			"journals": len(journals),
			"matched_journals": sum(j["status"] == "Matched" for j in journals),
			"accounts_with_variance": sum(row["status"] != "Matched" for row in accounts),
			"missing": sum(1 for slip in self.slips if not slip.journal_entry),
			# A draft is booked once it is submitted; a submitted slip should have been already
			"unbooked": sum(1 for slip in self.slips if slip.docstatus == 1 and not slip.journal_entry),
		}


class EmployeeBookings:
	"""What the journals booked with the employee as party, per (journal, employee)."""

	def __init__(self, lines: list, gl: list, payable_accounts: set):
		self.booked = {side: defaultdict(float) for side in ("earnings", "deductions", "net")}
		# Journals that name employees on every account of a side; a side booked only in part per
		# employee, such as just the advance recoveries, cannot be compared with the whole of it
		accounts = {"earnings": defaultdict(set), "deductions": defaultdict(set)}
		for line in lines:
			accounts[line.parentfield][line.journal_entry].add(line.account)
		named = defaultdict(set)
		for line in gl:
			if line.party_type != "Employee" or not line.party:
				continue
			key = (line.parent, line.party)
			if line.account in payable_accounts:
				self.booked["net"][key] -= line.signed
				continue
			named[line.parent].add(line.account)
			self.booked["earnings"][key] += flt(line.debit)
			self.booked["deductions"][key] += flt(line.credit)
		self.named = {
			side: {journal for journal, used in by_journal.items() if used and used <= named[journal]}
			for side, by_journal in accounts.items()
		}

	def part_of(self, side: str, journal: str, employee: str, expected: float, whole: "JournalSides") -> float | None:
		"""What the journal booked for the employee; None when only the whole journal is known to be off."""
		if side == "net" or journal in self.named[side]:
			return flt(self.booked[side][(journal, employee)], 2)
		return expected if whole.agrees(side, journal) else None


class JournalSides:
	"""Per journal: the earnings and the deductions it booked, on the accounts of its slips' components,
	against those of the slips."""

	def __init__(self, lines: list, gl: list, payable_accounts: set):
		self.register = {"earnings": defaultdict(float), "deductions": defaultdict(float)}
		self.booked = {"earnings": defaultdict(float), "deductions": defaultdict(float)}
		expense_accounts = set()
		for line in lines:
			self.register[line.parentfield][line.journal_entry] += flt(line.amount)
			if line.parentfield == "earnings":
				expense_accounts.add((line.journal_entry, line.account))
		for line in gl:
			if (line.parent, line.account) in expense_accounts:
				self.booked["earnings"][line.parent] += line.signed
			elif line.account not in payable_accounts:
				self.booked["deductions"][line.parent] -= line.signed
		# A deduction booked to an expense account, such as a correction of the pay, lowers the debit
		for line in lines:
			if line.parentfield == "deductions" and (line.journal_entry, line.account) in expense_accounts:
				self.booked["earnings"][line.journal_entry] += flt(line.amount)
				self.booked["deductions"][line.journal_entry] += flt(line.amount)

	def agrees(self, side: str, journal: str) -> bool:
		return abs(self.register[side][journal] - self.booked[side][journal]) < TOLERANCE


def difference(register: float, booked: float | None) -> float | None:
	"""Register less journal: what is not booked is a positive variance."""
	return None if booked is None else flt(register - booked, 2)


def status(in_register: bool, in_books: bool, difference: float) -> str:
	if not in_books:
		return "Not in GL"
	if not in_register:
		return "Only in GL"
	return "Matched" if abs(difference) < TOLERANCE else "Variance"

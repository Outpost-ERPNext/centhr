"""The payroll run of one company and period, step by step as the Payroll Entry form does it in Desk:
submit the entry (HRMS creates the draft salary slips), submit the slips, then request the payment."""

import re

import frappe
from frappe import _
from frappe.query_builder.functions import IfNull
from frappe.utils import getdate

from centhr.centhr.doctype.centhr_settings.centhr_settings import validate_payroll_cost_center
from centhr.payroll_dashboard import confidential, payment_request
from centhr.payroll_dashboard.settings import get_payroll_accounts, get_payroll_cost_center

# Bank and Cash journal entries pay the payroll out; HRMS links them to the entry by reference
PAYOUT_VOUCHER_TYPES = ["Bank Entry", "Cash Entry"]


BATCHES = confidential.STANDARD_BATCHES
SAVEPOINT = "payroll_generate"


class CostCenterMissing(frappe.ValidationError):
	"""The company has no payroll cost centre in CentHr Settings; the dashboard asks for one."""


class PayrollGenerator:
	"""Creates and submits the monthly Payroll Entries of a period: the Regular batch for employees still
	with the company, the Exited batch for those whose relieving date is in the period, or one of the
	company's confidential batches for the employees on its salary structures.

	HRMS pays an employee from the entry whose payroll payable account and currency match their salary
	structure assignment, and an entry names one department. So a batch gets one entry per account, currency
	and department of its employees; employees without a department stop the batch.
	Generating a batch again pays only those who are not paid yet: employees without a salary slip in the
	period who are on no payroll entry of it, such as someone who joined or was assigned a structure late."""

	def __init__(
		self,
		company: str,
		start_date: str,
		end_date: str,
		batch: str = "Regular",
		cost_center: str | None = None,
	):
		confidential.check_may_use(company, batch)
		self.company = company
		self.start_date = getdate(start_date)
		self.end_date = getdate(end_date)
		self.batch = batch
		self.cost_center = get_cost_center(company, cost_center)
		self.accounts = get_payroll_accounts(company)
		self.assignments: dict[str, frappe._dict] = {}

	def run(self) -> str:
		"""The batch's entry; for a batch with more than one account, currency or department, the first."""
		return self.generate()[0]

	def generate(self) -> list[str]:
		"""Creates, fills and submits one entry per payable account, currency and department. Returns their names.
		When an entry fails after others were made, the error names those made before it."""
		names = []
		for account, currency, department in self.get_entry_groups():
			frappe.db.savepoint(SAVEPOINT)
			try:
				names.append(self.make_group_entry(account, currency, department))
			except NobodyToPay:
				frappe.db.rollback(save_point=SAVEPOINT)
				frappe.clear_messages()
			except Exception as e:
				if not names:
					raise
				rollback_to(SAVEPOINT)
				# HRMS rolls back all it has not committed when it fails to make salary slips
				made = [name for name in names if frappe.db.exists("Payroll Entry", name)]
				if not made:
					raise
				raise PartlyGeneratedError(
					_("{0} Payroll entries made before this error: {1}.").format(
						frappe.utils.strip_html(str(e)).strip(), ", ".join(made)
					),
					made,
				) from e
		if not names:
			frappe.throw(
				_(
					"No employee of {0} is waiting for a salary slip in the {1} batch of this pay cycle. "
					"Employees who already have a salary slip or are on a payroll entry of the cycle are left out."
				).format(self.company, _(self.batch)),
				NobodyWaitingError,
				title=_("Nobody to Pay"),
			)
		return names

	def get_entry_groups(self) -> list[tuple[str, str, str]]:
		"""The (payroll payable account, currency, department) of each entry the batch needs."""
		groups = []
		missing = []
		for account, currency in self.get_pay_groups():
			waiting = self.get_waiting_employees(account, currency)
			missing += [row for row in waiting if not row.department]
			departments = sorted({row.department for row in waiting if row.department})
			groups += [(account, currency, department) for department in departments]
		if missing:
			frappe.throw(
				_("Payroll is booked by department. Set the department of these employees first: {0}").format(
					", ".join(f"{row.employee_name} ({row.employee})" for row in missing)
				),
				title=_("Department Missing"),
			)
		return groups

	def get_waiting_employees(self, account: str, currency: str) -> list:
		"""The batch's employees HRMS would pay from this account and currency, of every department."""
		entry = self.make_entry(account, currency)
		try:
			entry.fill_employee_details()
			self.keep_batch_employees(entry, (account, currency))
		except (frappe.ValidationError, NobodyToPay):
			# HRMS found nobody, or they are all paid already
			frappe.clear_messages()
			return []
		return entry.employees

	def make_group_entry(self, account: str, currency: str, department: str) -> str:
		# Insert first, as Desk does: the employee query reads defaults that insert sets
		entry = self.make_entry(account, currency, department).insert()
		try:
			entry.fill_employee_details()
		except frappe.ValidationError:
			# HRMS found nobody of the department paid from this account in this currency
			raise NobodyToPay from None
		self.keep_batch_employees(entry, (account, currency))
		self.set_payable_account(entry)
		# Asked for only once someone is paid in the currency
		entry.exchange_rate = self.get_exchange_rate(
			entry.currency, self.get_company_defaults().default_currency
		)
		try:
			entry.submit()
		except frappe.DoesNotExistError:
			# HRMS's own reload, after it rolled the entry back; see check_slips_made
			if frappe.db.exists("Payroll Entry", entry.name):
				raise
			frappe.clear_messages()
		check_slips_made(entry.name)
		return entry.name

	def set_payable_account(self, entry) -> None:
		"""Book employees on the company's default account to the one CentHr Settings names. Only once they
		are listed: HRMS finds them by the account on their salary structure assignment."""
		default = self.get_company_defaults().default_payroll_payable_account
		if self.accounts.payroll_payable_account and entry.payroll_payable_account == default:
			entry.payroll_payable_account = self.accounts.payroll_payable_account

	def make_entry(
		self, account: str | None = None, currency: str | None = None, department: str | None = None
	):
		defaults = self.get_company_defaults()
		currency = currency or defaults.default_currency
		# With its defaults, which the employee query reads
		return frappe.new_doc("Payroll Entry").update(
			{
				"company": self.company,
				"centhr_batch": self.batch,
				# The accrual is booked at the end of the period it pays for
				"posting_date": self.end_date,
				"payroll_frequency": "Monthly",
				"start_date": self.start_date,
				"end_date": self.end_date,
				"currency": currency,
				"exchange_rate": 1,
				"payroll_payable_account": account or defaults.default_payroll_payable_account,
				"cost_center": self.cost_center,
				"channel": self.accounts.channel,
				# HRMS lists only the employees of the department
				"department": department,
				"payment_account": self.accounts.payment_account or defaults.default_bank_account,
			}
		)

	def get_company_defaults(self) -> frappe._dict:
		defaults = frappe.get_cached_value(
			"Company",
			self.company,
			["default_currency", "default_payroll_payable_account", "default_bank_account"],
			as_dict=True,
		)
		if not defaults.default_payroll_payable_account:
			frappe.throw(
				_("Set the Default Payroll Payable Account of company {0} first.").format(self.company)
			)
		return defaults

	def get_exchange_rate(self, currency: str, company_currency: str) -> float:
		if currency == company_currency:
			return 1
		from erpnext.setup.utils import get_exchange_rate

		rate = get_exchange_rate(currency, company_currency, self.end_date)
		if not rate:
			frappe.throw(
				_("Add a Currency Exchange from {0} to {1} to pay salaries in {0}.").format(
					currency, company_currency
				)
			)
		return rate

	def get_pay_groups(self) -> list[tuple[str, str]]:
		"""The (payroll payable account, currency) pairs the company's employees are paid in, as their latest
		salary structure assignments say; the company's own first."""
		defaults = self.get_company_defaults()
		own = (defaults.default_payroll_payable_account, defaults.default_currency)
		groups = {
			self.group_of(row)
			for row in frappe.get_all(
				"Salary Structure Assignment",
				filters={"company": self.company, "docstatus": 1, "from_date": ["<=", self.end_date]},
				fields=["payroll_payable_account", "currency"],
				distinct=True,
			)
		}
		return [own, *sorted(groups - {own})]

	def group_of(self, assignment) -> tuple[str, str]:
		defaults = self.get_company_defaults()
		return (
			assignment.payroll_payable_account or defaults.default_payroll_payable_account,
			assignment.currency or defaults.default_currency,
		)

	def keep_batch_employees(self, entry, group: tuple[str, str] | None = None) -> None:
		"""HRMS lists everyone who is due a salary in the period. Each batch keeps its own part: those paid
		from this entry's account and currency, who are not paid by another entry of the period yet."""
		employees = [row.employee for row in entry.employees]
		batch_of = self.get_employee_batches(employees)
		paid = self.get_already_paid(employees)
		keep = [
			row
			for row in entry.employees
			if batch_of[row.employee] == self.batch
			and row.employee not in paid
			and (not group or self.group_of(self.assignments.get(row.employee) or frappe._dict()) == group)
		]
		if not keep:
			raise NobodyToPay
		entry.set("employees", keep)
		entry.number_of_employees = len(keep)

	def get_already_paid(self, employees: list[str]) -> set[str]:
		"""Employees with a salary slip in the period, or on a payroll entry of it whose slip was deleted: that
		entry creates their slip again (Create missing slips), so a second entry must not pay them."""
		if not employees:
			return set()
		with_slip = frappe.get_all(
			"Salary Slip",
			filters={
				"employee": ["in", employees],
				"company": self.company,
				"docstatus": ["!=", 2],
				"start_date": ["<=", self.end_date],
				"end_date": [">=", self.start_date],
			},
			pluck="employee",
		)
		entries = frappe.get_all(
			"Payroll Entry",
			filters={
				"company": self.company,
				"docstatus": ["!=", 2],
				"start_date": ["<=", self.end_date],
				"end_date": [">=", self.start_date],
			},
			pluck="name",
		)
		on_entry = frappe.get_all(
			"Payroll Employee Detail",
			filters={
				"parenttype": "Payroll Entry",
				"parent": ["in", entries or [""]],
				"employee": ["in", employees],
			},
			pluck="employee",
		)
		return set(with_slip) | set(on_entry)

	def get_employee_batches(self, employees: list[str]) -> dict[str, str]:
		"""A confidential salary structure has its own batch, also for those who left. Of everyone
		else, those who left in the period are the Exited batch."""
		confidential_batch = confidential.get_batch_of(self.company)
		structure_of = self.get_structures(employees)
		exited = self.get_exited(employees)
		return {
			employee: confidential_batch.get(structure_of.get(employee))
			or ("Exited" if employee in exited else "Regular")
			for employee in employees
		}

	def get_structures(self, employees: list[str]) -> dict[str, str]:
		"""Each employee's salary structure as assigned by the end of the period. Their latest assignment
		is kept, as it also says which account and currency they are paid in."""
		for row in frappe.get_all(
			"Salary Structure Assignment",
			filters={
				"employee": ["in", employees or [""]],
				"docstatus": 1,
				"from_date": ["<=", self.end_date],
			},
			fields=["employee", "salary_structure", "payroll_payable_account", "currency"],
			order_by="from_date asc",
		):
			self.assignments[row.employee] = row
		return {employee: row.salary_structure for employee, row in self.assignments.items()}

	def get_exited(self, employees: list[str]) -> set[str]:
		if not employees:
			return set()
		return set(
			frappe.get_all(
				"Employee",
				filters={
					"name": ["in", employees],
					"relieving_date": ["between", [self.start_date, self.end_date]],
				},
				pluck="name",
			)
		)


def get_cost_center(company: str, chosen: str | None = None) -> str:
	"""The cost centre chosen for this run, else the company's in CentHr Settings. Not the company's
	own default: that is often the main cost centre, which the company sites do not book payroll to."""
	cost_center = chosen or get_payroll_cost_center(company)
	if not cost_center:
		frappe.throw(
			_("Choose the cost center payroll of {0} is booked to.").format(company),
			CostCenterMissing,
			title=_("Payroll Cost Center Missing"),
		)
	validate_payroll_cost_center(company, cost_center)
	return cost_center


def get_entry_department(doc) -> str:
	"""The department of a payroll entry; one made without it takes the department all its employees share."""
	if doc.department or not doc.employees:
		return doc.department or ""
	departments = set(
		frappe.get_all(
			"Employee", filters={"name": ["in", [row.employee for row in doc.employees]]}, pluck="department"
		)
	)
	return (departments.pop() or "") if len(departments) == 1 else ""


def check_slips_made(entry: str) -> None:
	"""For 30 employees or fewer HRMS makes the salary slips while the entry is submitted. When a slip
	fails, HRMS rolls back everything not yet committed, the entry with it, and commits its error log;
	under tests it only marks the entry Failed. Either way the entry is not kept, and the error says why."""
	status, error = frappe.db.get_value("Payroll Entry", entry, ["status", "error_message"]) or (None, None)
	if status and status != "Failed":
		return
	error = frappe.utils.strip_html(error or get_failure_from_log(entry)).strip()
	frappe.throw(
		_("The salary slips of {0} could not be made, so the payroll entry was not kept. {1}")
		.format(entry, error)
		.strip(),
		title=_("Salary Slips Failed"),
	)


def get_failure_from_log(entry: str) -> str:
	"""The error HRMS logged when the entry's salary slips failed: the last line of its traceback."""
	log = frappe.get_all(
		"Error Log",
		filters={"method": _("Salary Slip {0} failed for Payroll Entry {1}").format("creation", entry)},
		fields=["name", "error"],
		order_by="creation desc",
		limit=1,
	)
	if not log:
		return ""
	last = next((line for line in reversed((log[0].error or "").splitlines()) if line.strip()), "")
	# "frappe.exceptions.ValidationError: Please set account ..." -> the message
	message = re.sub(r"^[\w.]+(Error|Exception):\s*", "", last.strip())
	return _("{0} (Error Log {1})").format(message, log[0].name)


def rollback_to(savepoint: str) -> None:
	"""Back to the savepoint; when HRMS committed since, the savepoint is gone and so is what it would undo."""
	try:
		frappe.db.rollback(save_point=savepoint)
	except Exception:
		frappe.db.rollback()


class NobodyToPay(Exception):
	"""No employee of the batch is left for an entry of one account, currency and department."""


class NobodyWaitingError(frappe.ValidationError):
	"""No employee of the batch waits to be paid in the period."""


class PartlyGeneratedError(frappe.ValidationError):
	"""An entry of the batch failed after others were made; `payroll_entries` are those that were."""

	def __init__(self, message: str, payroll_entries: list[str]):
		super().__init__(message)
		self.payroll_entries = payroll_entries


class PayrollRun:
	"""One Payroll Entry and the step it waits for. HRMS checks permissions in each step it runs."""

	def __init__(self, payroll_entry: str):
		self.entry = frappe.get_doc("Payroll Entry", payroll_entry)
		self.entry.check_permission("read")

	def summary(self) -> dict:
		entry = self.entry
		payouts = self.get_payouts()
		return {
			"name": entry.name,
			"company": entry.company,
			"batch": entry.get("centhr_batch") or "Regular",
			"status": entry.status,
			"docstatus": entry.docstatus,
			"number_of_employees": entry.number_of_employees,
			"salary_slips_created": entry.salary_slips_created,
			"salary_slips_submitted": entry.salary_slips_submitted,
			"payment_account": entry.payment_account,
			"error_message": entry.error_message,
			"payouts": payouts,
			"slip_counts": self.get_slip_counts(),
			"accruals": self.get_accruals(),
			"payment_request": payment_request.get_latest("Payroll", entry.name),
			# What the release step pays: submitted slips still withheld, also those held after the entry was filled
			"has_withheld_salaries": bool(
				frappe.db.exists(
					"Salary Slip", {"payroll_entry": entry.name, "docstatus": 1, "status": "Withheld"}
				)
			),
			"missing_slips": self.get_missing_slips(),
			"unbooked_slips": self.get_unbooked_slips(),
			"next_step": self.next_step(payouts),
		}

	def get_missing_slips(self) -> int:
		"""Employees of a submitted entry without a salary slip, after a run that failed part way or a slip
		that was deleted. Counted from the database, so slips the user may not read are not missing."""
		entry = self.entry
		if entry.docstatus != 1 or not entry.salary_slips_created:
			return 0
		have = frappe.db.count("Salary Slip", {"payroll_entry": entry.name, "docstatus": ["!=", 2]})
		return max(len(entry.employees) - have, 0)

	def get_unbooked_slips(self) -> int:
		"""Submitted salary slips of the entry that no accrual journal entry booked yet, and that HRMS
		would book: those with an earning or a deduction that goes into the accounts. A slip with nothing
		to book stays without a journal entry for good, so it does not hold the run up."""
		if self.entry.docstatus != 1:
			return 0
		slip = frappe.qb.DocType("Salary Slip")
		detail = frappe.qb.DocType("Salary Detail")
		bookable = (
			frappe.qb.from_(detail)
			.select(detail.parent)
			.distinct()
			.where(
				(detail.parenttype == "Salary Slip")
				& (detail.parentfield.isin(["earnings", "deductions"]))
				& (detail.amount != 0)
				& ((detail.do_not_include_in_total == 0) | (detail.do_not_include_in_accounts == 0))
			)
		)
		return len(
			frappe.qb.from_(slip)
			.select(slip.name)
			.where(
				(slip.payroll_entry == self.entry.name)
				& (slip.docstatus == 1)
				& (IfNull(slip.journal_entry, "") == "")
				& (slip.name.isin(bookable))
			)
			.run()
		)

	def next_step(self, payouts: list) -> str | None:
		entry = self.entry
		if entry.docstatus == 2 or entry.status == "Queued":
			return None
		if entry.docstatus == 0:
			return "submit"
		if not entry.salary_slips_created:
			return "create_slips"
		# Slips submitted outside the entry are booked before anything else, or the payment misses them
		if self.get_unbooked_slips():
			return "book_accrual"
		if not entry.salary_slips_submitted:
			return "submit_slips"
		if payouts:
			return None
		# The run ends with its payment request; the payment is made from the Payment Dashboard
		request = payment_request.get_latest("Payroll", entry.name)
		return None if payment_request.is_open(request) else "payment_request"

	def run_step(self, step: str, payment_account: str | None = None):
		steps = {
			"submit": self.submit,
			"create_slips": self.create_slips,
			"submit_slips": self.submit_slips,
			"book_accrual": self.book_accrual,
			"payment_request": lambda: self.request_payment(payment_account),
			"release_withheld": lambda: self.pay_out(payment_account, withheld=True),
			"cancel": self.cancel,
		}
		if step not in steps:
			frappe.throw(_("Unknown payroll step {0}.").format(step))
		steps[step]()

	def submit(self):
		if not self.entry.employees:
			self.entry.fill_employee_details()
			self.entry.save()
		self.entry.submit()

	def create_slips(self):
		"""Creates the slips the entry still lacks; HRMS leaves the existing ones alone. A failed run is
		reset first, so it shows its new outcome."""
		entry = self.entry
		if entry.docstatus != 1:
			frappe.throw(_("Submit the payroll entry before creating its salary slips."))
		if entry.status == "Failed" or entry.error_message:
			entry.check_permission("write")
			entry.db_set({"status": "Submitted", "error_message": ""})
		entry.create_salary_slips()

	def submit_slips(self):
		"""HRMS submits the drafts and books them. With no draft left that HRMS would submit, such as when
		every slip was submitted on its own, the slips just count as submitted."""
		entry = self.entry
		if count_drafts(entry):
			entry.submit_salary_slips()
		else:
			entry.check_permission("write")
			mark_slips_submitted(entry)

	def book_accrual(self):
		"""Books the accrual of submitted slips that have none, such as slips submitted one by one outside
		the payroll entry. HRMS books every submitted slip of the entry that no journal entry has booked."""
		entry = self.entry
		unbooked = entry.get_sal_slip_list(ss_status=1, as_dict=True)
		if not unbooked:
			frappe.throw(_("Every submitted salary slip of {0} is already booked.").format(entry.name))
		entry.make_accrual_jv_entry(unbooked)
		mark_slips_submitted(entry)

	def request_payment(self, payment_account: str | None):
		if not self.entry.salary_slips_submitted:
			frappe.throw(_("Submit the salary slips before requesting their payment."))
		self.set_payment_account(payment_account)
		payment_request.request_for_run(self.entry)

	def pay_out(self, payment_account: str | None, withheld: bool = False):
		"""Creates the draft bank entry of the withheld salaries once they are released, as Desk does;
		it is reviewed and submitted in Accounts. The run's other salaries are paid from the Payment
		Dashboard, after their payment request."""
		self.set_payment_account(payment_account)
		self.entry.make_bank_entry(for_withheld_salaries=withheld)

	def cancel(self):
		self.entry.cancel()
		payment_request.close_for_cancelled_run(self.entry.name)

	def set_payment_account(self, account: str | None):
		"""Payment Account can change on a submitted entry; HRMS pays out of it."""
		account = account or self.entry.payment_account
		if not account:
			frappe.throw(_("Choose the bank or cash account to pay the salaries from."))
		valid = frappe.db.exists(
			"Account",
			{
				"name": account,
				"company": self.entry.company,
				"is_group": 0,
				"account_type": ["in", ["Bank", "Cash"]],
			},
		)
		if not valid:
			frappe.throw(
				_("{0} is not a bank or cash account of company {1}.").format(account, self.entry.company)
			)
		if account != self.entry.payment_account:
			self.entry.check_permission("write")
			self.entry.db_set("payment_account", account)

	def get_slip_counts(self) -> dict:
		"""The run's salary slips the user may read, by draft and submitted."""
		statuses = frappe.get_list(
			"Salary Slip",
			filters={"payroll_entry": self.entry.name, "docstatus": ["!=", 2]},
			pluck="docstatus",
			limit_page_length=0,
		)
		return {"total": len(statuses), "draft": statuses.count(0), "submitted": statuses.count(1)}

	def get_accruals(self) -> list[dict]:
		"""The journal entries that booked the run's salaries when the slips were submitted. HRMS links
		the salary accrual from each slip, and the employer contribution accrual to the run itself."""
		names = set(
			frappe.get_all(
				"Salary Slip",
				filters={"payroll_entry": self.entry.name, "docstatus": 1, "journal_entry": ["is", "set"]},
				pluck="journal_entry",
				distinct=True,
			)
		) | set(
			frappe.get_all(
				"Journal Entry",
				filters=[
					["Journal Entry Account", "reference_type", "=", "Payroll Entry"],
					["Journal Entry Account", "reference_name", "=", self.entry.name],
					["voucher_type", "not in", PAYOUT_VOUCHER_TYPES],
				],
				pluck="name",
				distinct=True,
			)
		)
		return frappe.get_all(
			"Journal Entry",
			filters={"name": ["in", list(names) or [""]], "docstatus": ["!=", 2]},
			fields=["name", "docstatus", "title"],
			order_by="name asc",
		)

	def get_payouts(self) -> list[dict]:
		return frappe.get_all(
			"Journal Entry",
			filters=[
				["Journal Entry Account", "reference_type", "=", "Payroll Entry"],
				["Journal Entry Account", "reference_name", "=", self.entry.name],
				["voucher_type", "in", PAYOUT_VOUCHER_TYPES],
				["docstatus", "!=", 2],
			],
			fields=["name", "docstatus"],
			distinct=True,
		)


def count_drafts(entry) -> int:
	"""The entry's drafts that HRMS would submit. Drafts with a negative net pay never are."""
	return frappe.db.count("Salary Slip", {"payroll_entry": entry.name, "docstatus": 0, "net_pay": [">=", 0]})


def mark_slips_submitted(entry) -> None:
	"""The entry's slips count as submitted once no draft is left that HRMS would submit, so drafts with
	a negative net pay do not hold the run up."""
	drafts = count_drafts(entry)
	entry.db_set({"salary_slips_submitted": 0 if drafts else 1, "status": "Submitted", "error_message": ""})

"""Payroll Processing tab: the cycle's totals against the last cycle, its payroll entries and salary slips."""

import frappe
from frappe import _
from frappe.utils import flt
from frappe.utils.xlsxutils import build_xlsx_response, make_xlsx

from centhr.api.payroll import get_payroll_runs
from centhr.payroll_dashboard import confidential, permissions
from centhr.payroll_dashboard.scope import SLIP_FIELDS as SCOPE_SLIP_FIELDS
from centhr.payroll_dashboard.scope import Scope, totals

SLIP_ACTIONS = ("submit", "recalculate", "delete")
# Optional columns of the slip list, from the slip and from its employee
EXTRA_SLIP_FIELDS = (
	"designation",
	"branch",
	"salary_structure",
	"posting_date",
	"rounded_total",
	"gross_year_to_date",
)
EMPLOYEE_FIELDS = (
	"employment_type",
	"date_of_joining",
	"relieving_date",
	"grade",
	"gender",
	"payroll_cost_center",
	"default_shift",
)
# More drafts than this are recalculated in a background job, as a request could time out
RECALCULATE_IN_BACKGROUND = 50
PAYOUT_HEADERS = [
	"Employee ID",
	"Employee Name",
	"Department",
	"Paid By",
	"Bank",
	"Account Number",
	"Net Pay",
	"Status",
]
# The payroll sheet as Finance keeps it: header, salary slip field and column width. Remarks is
# left empty for them to fill in. The headers are ones the Excel reconciliation recognises.
SLIP_EXPORT_COLUMNS = [
	("Emp ID", "employee", 12),
	("Employee Name", "employee_name", 34),
	("Department", "department", 26),
	("Work Days", "total_working_days", 11),
	("Pay Days", "payment_days", 10),
	("Gross Pay", "gross_pay", 16),
	("Total Deductions", "total_deduction", 18),
	("Net Pay", "net_pay", 16),
	("Remarks", None, 32),
]
AMOUNT_FIELDS = ("gross_pay", "total_deduction", "net_pay")
# The columns the eye looks for first: who, and what they take home
HIGHLIGHTED_FIELDS = ("employee", "net_pay")
SHEET_STYLES = [
	{"bold": True, "font_color": "#FFFFFF", "bg_color": "#1B1F5E", "valign": "vcenter"},
	{"bg_color": "#FFFF00"},
	{"num_format": "#,##0.00"},
]
HEADER_STYLE, HIGHLIGHT_STYLE, AMOUNT_STYLE = range(3)


def get_processing(scope: Scope) -> dict:
	slips = scope.get_slips([*SCOPE_SLIP_FIELDS, *EXTRA_SLIP_FIELDS])
	add_advance_deductions(slips)
	add_employee_details(slips)
	before = scope.previous()
	current, previous = totals(slips), totals(before.get_slips())
	runs = get_payroll_runs(str(scope.from_date), str(scope.to_date), scope.company)
	return {
		"totals": current,
		# The cycle before this one, which the totals are compared with
		"previous": {**previous, "from_date": before.from_date, "to_date": before.to_date},
		"runs": runs,
		"slips": slips,
		# Confidential structure -> batch, for the batches this user may run
		"confidential_batches": confidential.get_visible_batches(scope.company) if scope.company else {},
		# Submit permission and the submitter roles of CentHr Settings; gates the Submit buttons
		"can_submit_slips": permissions.can_submit_slips(),
		# On a payroll entry of the cycle already: generating again leaves them out
		"listed_employees": get_listed_employees([run["name"] for run in runs]),
		"pay_groups": get_pay_groups(scope),
	}


def add_employee_details(slips: list) -> None:
	"""The employee's HR details for the optional columns of the slip list."""
	with_channel = frappe.get_meta("Employee").has_field("channel")
	employees = {
		row.name: row
		for row in frappe.get_all(
			"Employee",
			filters={"name": ["in", list({slip.employee for slip in slips}) or [""]]},
			fields=["name", *EMPLOYEE_FIELDS, *(["channel"] if with_channel else [])],
		)
	}
	for slip in slips:
		employee = employees.get(slip.employee) or {}
		slip.update({field: employee.get(field) for field in (*EMPLOYEE_FIELDS, "channel")})


def get_listed_employees(entries: list[str]) -> list[str]:
	if not entries:
		return []
	return frappe.get_all(
		"Payroll Employee Detail",
		filters={"parenttype": "Payroll Entry", "parent": ["in", entries]},
		pluck="employee",
		distinct=True,
	)


def get_pay_groups(scope: Scope) -> dict[str, str]:
	"""Employee -> "account · currency", for employees whose latest salary structure assignment pays them
	from another payroll payable account or in another currency than the company's: each such pair gets
	a payroll entry of its own."""
	if not scope.company:
		return {}
	company = frappe.get_cached_value(
		"Company", scope.company, ["default_payroll_payable_account", "default_currency"], as_dict=True
	)
	latest = {}
	for row in frappe.get_list(
		"Salary Structure Assignment",
		filters={"company": scope.company, "docstatus": 1, "from_date": ["<=", scope.to_date]},
		fields=["employee", "payroll_payable_account", "currency"],
		order_by="from_date asc",
		limit_page_length=0,
	):
		latest[row.employee] = (
			row.payroll_payable_account or company.default_payroll_payable_account,
			row.currency or company.default_currency,
		)
	own = (company.default_payroll_payable_account, company.default_currency)
	return {employee: " · ".join(group) for employee, group in latest.items() if group != own}


def add_advance_deductions(slips: list) -> None:
	"""`iou_deduction` on each slip: what it deducts to recover employee advances (IOUs), which is
	not a cost of the salary itself."""
	amounts = get_advance_deductions([slip.name for slip in slips])
	for slip in slips:
		slip.iou_deduction = amounts.get(slip.name, 0)


def get_advance_deductions(slips: list[str]) -> dict[str, float]:
	component = frappe.db.get_single_value("CentHr Settings", "iou_salary_component")
	if not component or not slips:
		return {}
	amounts: dict[str, float] = {}
	for line in frappe.get_all(
		"Salary Detail",
		filters={
			"parenttype": "Salary Slip",
			"parent": ["in", slips],
			"parentfield": "deductions",
			"salary_component": component,
		},
		fields=["parent", "amount"],
	):
		amounts[line.parent] = amounts.get(line.parent, 0) + flt(line.amount)
	return amounts


def get_payout_list(payroll_entry: str) -> dict:
	"""Who a payroll entry pays, how and how much. An employee paid by bank without an account
	number is flagged, as the bank cannot pay them."""
	entry = frappe.get_doc("Payroll Entry", payroll_entry)
	entry.check_permission("read")
	slips = frappe.get_list(
		"Salary Slip",
		filters={"payroll_entry": payroll_entry, "docstatus": ["!=", 2]},
		fields=[
			"name",
			"employee",
			"employee_name",
			"department",
			"status",
			"currency",
			"net_pay",
			"mode_of_payment",
			"bank_name",
			"bank_account_no",
		],
		order_by="employee asc",
		limit_page_length=0,
	)
	modes = dict(
		frappe.get_all(
			"Employee",
			filters={"name": ["in", [slip.employee for slip in slips] or [""]]},
			fields=["name", "salary_mode"],
			as_list=True,
		)
	)
	for slip in slips:
		slip.paid_by = slip.mode_of_payment or modes.get(slip.employee)
		slip.missing_account = slip.paid_by == "Bank" and not slip.bank_account_no
	return {
		"payroll_entry": entry.name,
		"rows": slips,
		"total": sum(flt(slip.net_pay) for slip in slips),
		"missing_accounts": sum(1 for slip in slips if slip.missing_account),
	}


def export_payout_list(payroll_entry: str) -> None:
	payouts = get_payout_list(payroll_entry)
	data = [
		[
			row.employee,
			row.employee_name,
			row.department,
			row.paid_by,
			row.bank_name,
			row.bank_account_no,
			row.net_pay,
			row.status,
		]
		for row in payouts["rows"]
	]
	build_xlsx_response([PAYOUT_HEADERS, *data], f"Payout list {payroll_entry}")


def export_slips(scope: Scope, names: list[str] | None = None) -> None:
	"""The cycle's salary slips as an Excel payroll sheet: one row per slip with its days and pay.
	`names` keeps the slips and the order the page shows."""
	frappe.has_permission("Salary Slip", "read", throw=True)
	slips = scope.get_slips()
	if names is not None:
		by_name = {slip.name: slip for slip in slips}
		slips = [by_name[name] for name in names if name in by_name]

	header = [_(label) for label, _field, _width in SLIP_EXPORT_COLUMNS]
	rows = [
		[slip.get(field) if field else None for _label, field, _width in SLIP_EXPORT_COLUMNS]
		for slip in slips
	]
	sheet = make_xlsx(
		[header, *rows],
		"Payroll",
		column_widths=[width for _label, _field, width in SLIP_EXPORT_COLUMNS],
		styles=slip_sheet_styles(len(rows)),
	)
	from frappe.desk.utils import provide_binary_file

	provide_binary_file(
		f"Payroll {scope.company or 'All Companies'} {scope.from_date} to {scope.to_date}",
		"xlsx",
		sheet.getvalue(),
	)


def slip_sheet_styles(row_count: int) -> dict:
	"""A dark header row, amounts with two decimals, and the highlighted columns in yellow. Only the
	cells that hold the sheet are styled, so the colour stops where the rows do."""
	cells = {(0, column): [HEADER_STYLE] for column in range(len(SLIP_EXPORT_COLUMNS))}
	for column, (_label, field, _width) in enumerate(SLIP_EXPORT_COLUMNS):
		style = [HIGHLIGHT_STYLE] * (field in HIGHLIGHTED_FIELDS) + [AMOUNT_STYLE] * (field in AMOUNT_FIELDS)
		if style:
			cells.update({(row, column): style for row in range(1, row_count + 1)})
	return {"styles": SHEET_STYLES, "cell_styles": cells}


def update_slips(action: str, names: list[str]) -> dict:
	"""Runs `action` on each draft slip; one failure does not stop the others."""
	if action not in SLIP_ACTIONS:
		frappe.throw(_("Unknown action {0}.").format(action))
	if action == "submit":
		# One clear message rather than the same refusal on every slip
		permissions.check_can_submit_slips()
		return submit_slips(names)
	return each_slip(names, lambda name: run_slip_action(action, name))


def each_slip(names: list[str], act) -> dict:
	"""Runs `act` on each slip in a savepoint of its own and reports which were done and why others failed."""
	done, failed = [], []
	for name in names:
		frappe.db.savepoint("slip_action")
		try:
			act(name)
			done.append(name)
		except Exception as e:
			frappe.db.rollback(save_point="slip_action")
			failed.append({"name": name, "error": frappe.utils.strip_html(str(e))})
	frappe.clear_messages()
	return {"done": done, "failed": failed}


def submit_slips(names: list[str]) -> dict:
	"""Submits draft slips the way their payroll entry does, so each one is booked: the slips of an entry
	are submitted together and HRMS books their accrual journal entry with them. A slip without a payroll
	entry is submitted on its own, as in Desk."""
	by_entry: dict[str | None, list[str]] = {}
	for row in frappe.get_all(
		"Salary Slip", filters={"name": ["in", names or [""]]}, fields=["name", "payroll_entry"]
	):
		by_entry.setdefault(row.payroll_entry, []).append(row.name)
	known = {name for group in by_entry.values() for name in group}
	result = {
		"done": [],
		"failed": [
			{"name": name, "error": _("Salary slip not found.")} for name in names if name not in known
		],
	}
	for entry, slips in by_entry.items():
		outcome = (
			submit_entry_slips(entry, slips)
			if entry
			else each_slip(slips, lambda name: run_slip_action("submit", name))
		)
		result["done"] += outcome["done"]
		result["failed"] += outcome["failed"]
	return result


def submit_entry_slips(payroll_entry: str, names: list[str]) -> dict:
	"""As HRMS's Submit Salary Slips does for the chosen slips only: submit them, book the accrual of every
	submitted slip of the entry that is not booked yet, and email the slips when Payroll Settings asks.
	When the accrual cannot be booked, none of the slips stays submitted."""
	from centhr.api.payroll_run import mark_slips_submitted

	entry = frappe.get_doc("Payroll Entry", payroll_entry)
	frappe.db.savepoint("entry_slips")
	submitted: list = []
	failed: list[dict] = []
	# HRMS emails the slips once the accrual is booked, not one by one
	frappe.flags.via_payroll_entry = True
	try:
		# Booking the accrual changes the entry
		entry.check_permission("write")
		for name in names:
			frappe.db.savepoint("slip_action")
			try:
				submitted.append(submit_one(name))
			except Exception as e:
				frappe.db.rollback(save_point="slip_action")
				failed.append({"name": name, "error": frappe.utils.strip_html(str(e))})
		if submitted:
			entry.make_accrual_jv_entry(entry.get_sal_slip_list(ss_status=1, as_dict=True))
			entry.email_salary_slip(submitted)
			mark_slips_submitted(entry)
	except Exception as e:
		# Nothing of the entry stays submitted without its accrual
		frappe.db.rollback(save_point="entry_slips")
		reason = _("Not submitted: {0}").format(frappe.utils.strip_html(str(e)))
		already = {row["name"] for row in failed}
		failed += [{"name": name, "error": reason} for name in names if name not in already]
		submitted = []
	finally:
		frappe.flags.via_payroll_entry = False
	frappe.clear_messages()
	return {"done": [slip.name for slip in submitted], "failed": failed}


def submit_one(name: str):
	doc = frappe.get_doc("Salary Slip", name)
	if doc.docstatus != 0:
		frappe.throw(_("Only draft salary slips can be changed."))
	if flt(doc.net_pay) < 0:
		frappe.throw(_("Net pay is below zero. Correct the slip or delete it."))
	doc.submit()
	return doc


def delete_negative_slips(scope: Scope) -> dict:
	"""Delete the cycle's draft salary slips that pay less than nothing, so they can be corrected and
	generated again. A slip of exactly zero can be right, such as a month of unpaid leave, so it stays."""
	negative = [slip.name for slip in scope.get_slips() if slip.docstatus == 0 and (slip.net_pay or 0) < 0]
	return update_slips("delete", negative)


def run_slip_action(action: str, name: str):
	doc = frappe.get_doc("Salary Slip", name)
	if doc.docstatus != 0:
		frappe.throw(_("Only draft salary slips can be changed."))
	if action == "delete":
		doc.delete()
	elif action == "submit":
		doc.submit()
	else:
		# Saving a draft slip makes HRMS work its days and amounts out again
		doc.save()


SLIP_FIELDS = [
	"name",
	"employee",
	"employee_name",
	"department",
	"designation",
	"company",
	"status",
	"docstatus",
	"start_date",
	"end_date",
	"salary_structure",
	"payroll_entry",
	"journal_entry",
	"currency",
	"total_working_days",
	"payment_days",
	"absent_days",
	"leave_without_pay",
	"gross_pay",
	"total_deduction",
	"net_pay",
	"bank_name",
	"bank_account_no",
]


def get_slip_details(name: str) -> dict:
	"""One salary slip for the quick view: its days, earnings, deductions and net pay."""
	doc = frappe.get_doc("Salary Slip", name)
	doc.check_permission("read")
	return {
		**{field: doc.get(field) for field in SLIP_FIELDS},
		"earnings": component_lines(doc.earnings),
		"deductions": component_lines(doc.deductions),
		# The quick view shows this deduction apart: it recovers an advance, it is not a cost of the salary
		"iou_component": frappe.db.get_single_value("CentHr Settings", "iou_salary_component"),
		"irregular_days": get_irregular_days(doc),
	}


def get_irregular_days(slip) -> list[dict]:
	"""The slip's days with submitted attendance other than Present: absence, half days, leave and work
	from home, as the attendance records them. Only for a user who may read that attendance."""
	if not frappe.has_permission("Attendance", "read"):
		return []
	return frappe.get_list(
		"Attendance",
		filters={
			"employee": slip.employee,
			"docstatus": 1,
			"attendance_date": ["between", [slip.start_date, slip.end_date]],
			"status": ["!=", "Present"],
		},
		fields=["name", "attendance_date", "status", "leave_type"],
		order_by="attendance_date asc",
	)


def component_lines(rows: list) -> list[dict]:
	return [{"salary_component": row.salary_component, "amount": row.amount} for row in rows]


# Recalculate every draft of the cycle


def recalculate_drafts(scope: Scope) -> dict:
	"""Works out every draft slip of the cycle again. Submitted slips are not touched. Many drafts are
	recalculated in a background job; the answer then says so."""
	frappe.has_permission("Salary Slip", "write", throw=True)
	drafts = [slip.name for slip in scope.get_slips(["name", "docstatus"]) if slip.docstatus == 0]
	if len(drafts) > RECALCULATE_IN_BACKGROUND:
		frappe.enqueue(
			recalculate_slips,
			queue="long",
			timeout=3000,
			job_id=f"centhr-recalculate-{scope.company}-{scope.from_date}",
			deduplicate=True,
			names=drafts,
		)
		return {"queued": True, "count": len(drafts), "done": [], "failed": []}
	return {"queued": False, "count": len(drafts), **recalculate_slips(drafts)}


def recalculate_slips(names: list[str]) -> dict:
	return each_slip(names, lambda name: run_slip_action("recalculate", name))


# Salary register: every earning and deduction in its own column


def export_salary_register(scope: Scope, names: list[str] | None = None) -> None:
	"""The cycle's salary slips as a salary register: the employee, the days, one column per earning, gross
	pay, one column per deduction, total deduction and net pay, with a totals row. `names` keeps the slips
	and the order the page shows."""
	frappe.has_permission("Salary Slip", "read", throw=True)
	register = SalaryRegister(scope, names)
	from frappe.desk.utils import provide_binary_file

	provide_binary_file(
		_("Salary register {0} {1} to {2}").format(
			scope.company or _("All Companies"), scope.from_date, scope.to_date
		),
		"xlsx",
		register.build(),
	)


class SalaryRegister:
	EMPLOYEE_COLUMNS = (
		("Emp ID", "employee", 12),
		("Employee Name", "employee_name", 30),
		("Date of Joining", "date_of_joining", 14),
		("Department", "department", 24),
		("Designation", "designation", 22),
		("Branch", "branch", 16),
		("Work Days", "total_working_days", 10),
		("Absent", "absent_days", 9),
		("LWP", "leave_without_pay", 8),
		("Pay Days", "payment_days", 10),
	)

	def __init__(self, scope: Scope, names: list[str] | None = None):
		self.scope = scope
		slips = scope.get_slips([*SCOPE_SLIP_FIELDS, "designation", "branch"])
		if names is not None:
			by_name = {slip.name: slip for slip in slips}
			slips = [by_name[name] for name in names if name in by_name]
		self.slips = slips
		add_employee_details(self.slips)
		self.amounts: dict[tuple[str, str, str], float] = {}
		lines = frappe.get_all(
			"Salary Detail",
			filters={
				"parenttype": "Salary Slip",
				"parent": ["in", [slip.name for slip in slips] or [""]],
				"parentfield": ["in", ["earnings", "deductions"]],
			},
			fields=["parent", "parentfield", "salary_component", "amount"],
		)
		kinds: dict[str, set] = {"earnings": set(), "deductions": set()}
		for line in lines:
			key = (line.parent, line.parentfield, line.salary_component)
			self.amounts[key] = self.amounts.get(key, 0) + flt(line.amount)
			kinds[line.parentfield].add(line.salary_component)
		self.earnings = sorted(kinds["earnings"])
		self.deductions = sorted(kinds["deductions"])

	def header(self) -> list[str]:
		return [
			*(_(label) for label, _field, _width in self.EMPLOYEE_COLUMNS),
			*self.earnings,
			_("Gross Pay"),
			*self.deductions,
			_("Total Deduction"),
			_("Net Pay"),
		]

	def row(self, slip) -> list:
		return [
			*(slip.get(field) for _label, field, _width in self.EMPLOYEE_COLUMNS),
			*(self.amounts.get((slip.name, "earnings", c), 0) for c in self.earnings),
			flt(slip.gross_pay),
			*(self.amounts.get((slip.name, "deductions", c), 0) for c in self.deductions),
			flt(slip.total_deduction),
			flt(slip.net_pay),
		]

	def build(self) -> bytes:
		"""A title, a line on the period, then the table with a filter, frozen headings and a totals row that
		follows the filter."""
		from io import BytesIO

		from openpyxl import Workbook
		from openpyxl.styles import Font, PatternFill
		from openpyxl.utils import get_column_letter

		book = Workbook()
		sheet = book.active
		sheet.title = _("Salary Register")[:31]
		header = self.header()
		currencies = sorted({slip.currency for slip in self.slips if slip.currency})
		sheet.append([_("Salary register: {0}").format(self.scope.company or _("All Companies"))])
		sheet.append(
			[
				_("{0} to {1} · Currency {2} · {3} employees · Exported {4}").format(
					self.scope.from_date,
					self.scope.to_date,
					", ".join(currencies) or "-",
					len(self.slips),
					frappe.utils.format_datetime(frappe.utils.now_datetime()),
				)
			]
		)
		sheet["A1"].font = Font(bold=True, size=14)
		sheet["A2"].font = Font(italic=True, color="666666")
		sheet.append([])
		header_row = 4
		sheet.append(header)
		for column in range(1, len(header) + 1):
			cell = sheet.cell(row=header_row, column=column)
			cell.font = Font(bold=True, color="FFFFFF")
			cell.fill = PatternFill("solid", fgColor="1B1F5E")
		for slip in self.slips:
			sheet.append(self.row(slip))
		first, last = header_row + 1, header_row + len(self.slips)
		money_from = len(self.EMPLOYEE_COLUMNS) + 1
		totals = [_("Total")] + [None] * (len(header) - 1)
		for column in range(len(self.EMPLOYEE_COLUMNS) - 3, len(header) + 1):
			letter = get_column_letter(column)
			totals[column - 1] = f"=SUBTOTAL(9,{letter}{first}:{letter}{max(last, first)})"
		sheet.append(totals)
		for cell in sheet[sheet.max_row]:
			cell.font = Font(bold=True)
		for column in range(money_from, len(header) + 1):
			for row in range(first, sheet.max_row + 1):
				sheet.cell(row=row, column=column).number_format = "#,##0.00"
		for column, (_label, _field, width) in enumerate(self.EMPLOYEE_COLUMNS, start=1):
			sheet.column_dimensions[get_column_letter(column)].width = width
		for column in range(money_from, len(header) + 1):
			sheet.column_dimensions[get_column_letter(column)].width = max(
				12, len(str(header[column - 1])) + 2
			)
		sheet.auto_filter.ref = f"A{header_row}:{get_column_letter(len(header))}{max(last, header_row)}"
		sheet.freeze_panes = sheet.cell(row=first, column=3)
		output = BytesIO()
		book.save(output)
		return output.getvalue()

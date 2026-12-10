"""Executive Salary Breakdown: CTC, gross, deductions and net pay month by month, by department and
employee, for any range of dates. The Analytics tab opens on it."""

from io import BytesIO

import frappe
from frappe import _
from frappe.utils import add_months, flt, format_datetime, get_first_day, getdate, now_datetime

FIGURES = ("ctc", "gross_pay", "deductions", "net_pay")
# Header fill of each figure's column in the Excel export
FIGURE_FILLS = {"ctc": "0E7490", "gross_pay": "166534", "deductions": "991B1B", "net_pay": "064E3B"}
GROUPINGS = ("dept_employee", "department", "employee")


def blank() -> dict:
	return dict.fromkeys(FIGURES, 0.0)


class SalaryBreakdown:
	"""Submitted salary slips that overlap the range, each counted in the month it ends in.

	CTC is monthly: the annual cost to company of the employee's salary structure assignment, or
	else of the employee, spread over twelve months; without either, the assignment's base."""

	def __init__(
		self,
		from_date,
		to_date,
		company: str | None = None,
		department: str | None = None,
		employee: str | None = None,
	):
		self.from_date, self.to_date = sorted((getdate(from_date), getdate(to_date)))
		self.company = company or None
		self.department = department or None
		self.employee = (employee or "").strip() or None

	def months(self) -> list[dict]:
		months, month = [], get_first_day(self.from_date)
		while month <= self.to_date:
			months.append({"key": month.strftime("%Y-%m"), "label": month.strftime("%b %Y")})
			month = getdate(add_months(month, 1))
		return months

	def get_slips(self) -> list:
		if not frappe.has_permission("Salary Slip", "read"):
			return []
		filters = {
			"docstatus": 1,
			"start_date": ["<=", self.to_date],
			"end_date": [">=", self.from_date],
		}
		if self.company:
			filters["company"] = self.company
		if self.department:
			filters["department"] = ["in", self.departments()]
		or_filters = None
		if self.employee:
			or_filters = {
				"employee": ["like", f"%{self.employee}%"],
				"employee_name": ["like", f"%{self.employee}%"],
			}
		# Through get_list, so the confidential salary structure rules hide what they hide
		return frappe.get_list(
			"Salary Slip",
			filters=filters,
			or_filters=or_filters,
			fields=[
				"name",
				"employee",
				"employee_name",
				"department",
				"start_date",
				"end_date",
				"currency",
				"gross_pay",
				"total_deduction",
				"net_pay",
				"payment_days",
			],
			order_by="end_date asc, employee asc",
			limit_page_length=0,
		)

	def departments(self) -> list[str]:
		"""The department and every department under it."""
		return [self.department, *frappe.db.get_descendants("Department", self.department)]

	def get_ctc(self, employees: list[str]) -> dict[str, float]:
		"""Monthly CTC per employee, as of the end of the range."""
		if not employees:
			return {}
		# The latest assignment by the end of the range; it holds the annual CTC and the monthly base
		assignments = {}
		if frappe.has_permission("Salary Structure Assignment", "read"):
			for row in frappe.get_list(
				"Salary Structure Assignment",
				filters={"employee": ["in", employees], "docstatus": 1, "from_date": ["<=", self.to_date]},
				fields=["employee", "ctc", "base"],
				order_by="from_date desc",
				limit_page_length=0,
			):
				assignments.setdefault(row.employee, row)
		annual = dict(
			frappe.get_all(
				"Employee",
				filters={"name": ["in", employees], "ctc": [">", 0]},
				fields=["name", "ctc"],
				as_list=True,
			)
		)
		result = {}
		for employee in employees:
			assignment = assignments.get(employee) or frappe._dict()
			yearly = flt(assignment.ctc) or flt(annual.get(employee))
			result[employee] = yearly / 12 if yearly else flt(assignment.base)
		return result

	def month_of(self, slip, keys: list[str]) -> str:
		for day in (slip.end_date, slip.start_date):
			key = getdate(day).strftime("%Y-%m")
			if key in keys:
				return key
		return keys[-1]

	def run(self) -> dict:
		months = self.months()
		keys = [m["key"] for m in months]
		slips = self.get_slips()
		ctc = self.get_ctc(list({slip.employee for slip in slips}))

		employees: dict[str, dict] = {}
		for slip in slips:
			row = employees.setdefault(
				slip.employee,
				{
					"employee": slip.employee,
					"employee_name": slip.employee_name,
					"department": slip.department or _("No department"),
					"currency": slip.currency,
					"months": {key: blank() for key in keys},
					**blank(),
				},
			)
			# The latest slip names the department
			row["department"] = slip.department or row["department"]
			month = row["months"][self.month_of(slip, keys)]
			figures = {
				"gross_pay": flt(slip.gross_pay),
				"deductions": flt(slip.total_deduction),
				"net_pay": flt(slip.net_pay),
			}
			# CTC once per month, however many runs paid the employee in it
			if not month["ctc"]:
				figures["ctc"] = ctc.get(slip.employee, 0.0)
			for figure, value in figures.items():
				month[figure] += value
				row[figure] += value

		groups: dict[str, dict] = {}
		for row in employees.values():
			group = groups.setdefault(
				row["department"],
				{
					"department": row["department"],
					"employees": [],
					"months": {key: blank() for key in keys},
					**blank(),
				},
			)
			group["employees"].append(row)
			add_figures(group, row, keys)
		for group in groups.values():
			group["employee_count"] = len(group["employees"])
			group["employees"].sort(key=lambda r: -r["gross_pay"])

		grand = {"headcount": len(employees), "months": {key: blank() for key in keys}, **blank()}
		for group in groups.values():
			add_figures(grand, group, keys)

		return {
			"from_date": self.from_date,
			"to_date": self.to_date,
			"currency": self.currency(slips),
			"months": months,
			"grand_totals": grand,
			"department_groups": sorted(groups.values(), key=lambda g: -g["gross_pay"]),
			"employee_list": sorted(employees.values(), key=lambda r: -r["gross_pay"]),
		}

	def currency(self, slips: list) -> str | None:
		if self.company:
			return frappe.get_cached_value("Company", self.company, "default_currency")
		return slips[0].currency if slips else None

	def export(self, grouping: str = "dept_employee") -> None:
		frappe.has_permission("Salary Slip", "read", throw=True)
		if grouping not in GROUPINGS:
			grouping = GROUPINGS[0]
		content = BreakdownSheet(self, self.run(), grouping).build()
		from frappe.desk.utils import provide_binary_file

		provide_binary_file(f"Executive Salary Breakdown {self.from_date} to {self.to_date}", "xlsx", content)


def add_figures(target: dict, source: dict, keys: list[str]) -> None:
	for figure in FIGURES:
		target[figure] += source[figure]
		for key in keys:
			target["months"][key][figure] += source["months"][key][figure]


class BreakdownSheet:
	"""The breakdown as a styled Excel sheet, in the layout of a salary register: two header rows per
	month, department rows in bold with their employees under them, and a grand total."""

	HEADER_FILL = "1B1F5E"
	FIRST_DATA_ROW = 6

	def __init__(self, breakdown: SalaryBreakdown, data: dict, grouping: str):
		self.breakdown, self.data, self.grouping = breakdown, data, grouping

	def build(self) -> bytes:
		from openpyxl import Workbook

		self.book = Workbook()
		self.sheet = self.book.active
		self.sheet.title = _("Executive Salary Breakdown")[:31]
		self.write_title()
		self.write_headers()
		row = self.FIRST_DATA_ROW
		for label, count, source, kind in self.lines():
			self.write_line(row, label, count, source, kind, index=row - self.FIRST_DATA_ROW)
			row += 1
		self.write_line(
			row, _("Grand Total"), self.data["grand_totals"]["headcount"], self.data["grand_totals"], "total"
		)
		self.sheet.freeze_panes = f"C{self.FIRST_DATA_ROW}"
		self.sheet.column_dimensions["A"].width = 40
		for column in range(2, 3 + 4 * len(self.data["months"])):
			self.sheet.column_dimensions[self.letter(column)].width = 16
		output = BytesIO()
		self.book.save(output)
		return output.getvalue()

	def lines(self):
		"""(label, employee count, figures, kind) for each row, as the grouping shows them."""
		if self.grouping == "employee":
			for emp in self.data["employee_list"]:
				yield f"{emp['employee']} - {emp['employee_name']} ({emp['department']})", 1, emp, "employee"
			return
		for group in self.data["department_groups"]:
			yield group["department"], group["employee_count"], group, "department"
			if self.grouping == "dept_employee":
				for emp in group["employees"]:
					yield f"    ↳ {emp['employee']} - {emp['employee_name']}", 1, emp, "employee"

	@staticmethod
	def letter(column: int) -> str:
		from openpyxl.utils import get_column_letter

		return get_column_letter(column)

	def write_title(self):
		from openpyxl.styles import Font

		b = self.breakdown
		self.sheet["A1"] = _("Executive Salary Breakdown")
		self.sheet["A1"].font = Font(size=13, bold=True)
		grouping = {
			"dept_employee": _("Department and employee"),
			"department": _("Department"),
			"employee": _("Employee"),
		}[self.grouping]
		meta = [
			_("Company: {0}").format(b.company or _("All companies")),
			_("Period: {0} to {1}").format(
				frappe.format(b.from_date, "Date"), frappe.format(b.to_date, "Date")
			),
			_("Currency: {0}").format(self.data["currency"] or ""),
			_("Department: {0}").format(b.department or _("All departments")),
			_("Grouping: {0}").format(grouping),
			_("Exported: {0}").format(format_datetime(now_datetime())),
		]
		if b.employee:
			meta.insert(4, _("Employee: {0}").format(b.employee))
		self.sheet["A2"] = "   |   ".join(meta)
		self.sheet["A2"].font = Font(size=9.5, italic=True, color="64748B")

	def write_headers(self):
		from openpyxl.styles import Alignment, Font, PatternFill

		white = Font(bold=True, color="FFFFFF")
		header = PatternFill("solid", fgColor=self.HEADER_FILL)
		first_label = _("Employee") if self.grouping == "employee" else _("Department / Employee")
		for column, label in ((1, first_label), (2, _("Employees"))):
			self.sheet.merge_cells(start_row=4, start_column=column, end_row=5, end_column=column)
			cell = self.sheet.cell(row=4, column=column, value=label)
			cell.font, cell.fill = white, header
			cell.alignment = Alignment(horizontal="left" if column == 1 else "center", vertical="center")
		labels = {
			"ctc": _("CTC"),
			"gross_pay": _("Gross Pay"),
			"deductions": _("Deductions"),
			"net_pay": _("Net Pay"),
		}
		for index, month in enumerate(self.data["months"]):
			start = 3 + 4 * index
			self.sheet.merge_cells(start_row=4, start_column=start, end_row=4, end_column=start + 3)
			cell = self.sheet.cell(row=4, column=start, value=month["label"])
			cell.font, cell.fill, cell.alignment = white, header, Alignment(horizontal="center")
			for offset, figure in enumerate(FIGURES):
				cell = self.sheet.cell(row=5, column=start + offset, value=labels[figure])
				cell.font = white
				cell.fill = PatternFill("solid", fgColor=FIGURE_FILLS[figure])
				cell.alignment = Alignment(horizontal="right")

	def write_line(self, row: int, label: str, count: int, source: dict, kind: str, index: int = 0):
		from openpyxl.styles import Border, Font, PatternFill, Side

		thin = Side(style="thin", color="CBD5E1")
		if kind == "department":
			fill = PatternFill("solid", fgColor="F1F5F9")
			medium = Side(style="medium", color="64748B")
			border, font = Border(left=thin, right=thin, top=medium, bottom=medium), Font(bold=True)
		elif kind == "total":
			fill = PatternFill("solid", fgColor="E2E8F0")
			black = Side(style="thin", color="000000")
			border = Border(left=black, right=black, top=black, bottom=Side(style="double", color="000000"))
			font = Font(bold=True, size=10.5)
		else:
			fill = PatternFill("solid", fgColor="F8FAFC" if index % 2 else "FFFFFF")
			border, font = Border(left=thin, right=thin, top=thin, bottom=thin), Font()
		values = [label, count]
		for month in self.data["months"]:
			values += [flt(source["months"][month["key"]][figure], 2) for figure in FIGURES]
		for column, value in enumerate(values, start=1):
			cell = self.sheet.cell(row=row, column=column, value=value)
			cell.fill, cell.border, cell.font = fill, border, font
			if column > 2:
				cell.number_format = "#,##0.00"

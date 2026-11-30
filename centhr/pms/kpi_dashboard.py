"""KPI Dashboard: how a month's KPI Results stand for the employees in scope, and over the months before."""

import frappe
from frappe.utils import add_months, flt, getdate

from centhr.pms import employees
from centhr.pms.period import MONTHS, KpiMonth

RESULT = "KPI Result"
TEMPLATE = "KPI Template"
# A score belongs to the first band whose floor it reaches
BANDS = (("excellent", 90), ("good", 75), ("average", 60), ("needs_improvement", 0))
TREND_CHOICES = (3, 6, 12)


class KpiOverview:
	"""Every employee in scope with their KPI Result of the month. A result counts as submitted, and
	its score counts, only once it is submitted."""

	def __init__(
		self,
		fiscal_year: str,
		month: str,
		company: str | None = None,
		department: str | None = None,
		designation: str | None = None,
		employee: str | None = None,
		trend_months: int = 6,
	):
		self.month = KpiMonth(fiscal_year, month)
		self.staff = employees.get_employees(company, department, designation, employee)
		self.names = [e.name for e in self.staff]
		self.trend_months = trend_months if trend_months in TREND_CHOICES else 6

	def run(self) -> dict:
		rows = self.get_rows()
		scores = [row["overall_score"] for row in rows if row["kpi_submitted"]]
		trend = self.get_trend()
		average = mean(scores)
		before = trend[-2]["avg_score"] if len(trend) > 1 else None
		return {
			"rows": rows,
			"summary": {
				"total_employees": len(rows),
				"kpi_submitted": len(scores),
				"pending_reviews": len(rows) - len(scores),
				"avg_score": average,
				"avg_score_delta": round(average - before, 2)
				if average is not None and before is not None
				else None,
			},
			"distribution": get_distribution(scores),
			"trend": trend,
		}

	def get_rows(self) -> list[dict]:
		results = self.get_by_employee(RESULT, ["name", "docstatus", "overall_score", "remark", "modified"])
		templates = self.get_by_employee(TEMPLATE, ["name", "docstatus"])
		return [self.make_row(e, results.get(e.name), templates.get(e.name)) for e in self.staff]

	def make_row(self, employee, result, template) -> dict:
		submitted = bool(result) and result.docstatus == 1
		return {
			"employee": employee.name,
			"employee_name": employee.employee_name,
			"company": employee.company,
			"department": employee.department,
			"designation": employee.designation,
			"kpi_submitted": submitted,
			"overall_score": flt(result.overall_score, 2) if submitted else None,
			"remark": result.remark if submitted else None,
			# A draft result is there to be filled in; without one the template comes first
			"kpi_result_name": result.name if result else None,
			"kpi_modified": result.modified if submitted else None,
			"kpi_template": template.name if template else None,
		}

	def get_by_employee(self, doctype: str, fields: list[str]) -> dict:
		"""The month's record of each employee; cancelled ones do not count."""
		if not self.names:
			return {}
		rows = frappe.get_all(
			doctype,
			filters={
				"employee": ["in", self.names],
				"fiscal_year": self.month.fiscal_year,
				"month": self.month.month,
				"docstatus": ["!=", 2],
			},
			fields=["employee", *fields],
			order_by="docstatus asc",
		)
		return {row.employee: row for row in rows}

	def get_trend(self) -> list[dict]:
		"""Average score and submitted results of each of the last months, oldest first, ending
		with the chosen month. A month without results has no average."""
		months = self.get_months()
		stats = self.get_month_stats([m for _label, m in months if m])
		return [
			{
				"label": label,
				"avg_score": stats[month]["avg_score"] if month in stats else None,
				"submitted_count": stats[month]["submitted_count"] if month in stats else 0,
			}
			for label, month in months
		]

	def get_months(self) -> list[tuple[str, KpiMonth | None]]:
		"""(label, month) of each trend month. A month no fiscal year covers has a label only."""
		years = frappe.get_all(
			"Fiscal Year", fields=["name", "year_start_date", "year_end_date"], order_by="name asc"
		)
		end = self.month.start
		months = []
		for back in range(self.trend_months - 1, -1, -1):
			day = getdate(add_months(end, -back))
			label = f"{MONTHS[day.month - 1]} {day.year}"
			months.append((label, self.find_month(day, years)))
		return months

	def find_month(self, day, years: list) -> KpiMonth | None:
		covering = [y.name for y in years if y.year_start_date <= day <= y.year_end_date]
		if not covering:
			return None
		# The chosen fiscal year wins where several cover the day
		year = self.month.fiscal_year if self.month.fiscal_year in covering else covering[0]
		return KpiMonth(year, MONTHS[day.month - 1])

	def get_month_stats(self, months: list[KpiMonth]) -> dict[KpiMonth, dict]:
		if not self.names or not months:
			return {}
		rows = frappe.get_all(
			RESULT,
			filters={
				"employee": ["in", self.names],
				"docstatus": 1,
				"fiscal_year": ["in", list({m.fiscal_year for m in months})],
				"month": ["in", list({m.month for m in months})],
			},
			fields=[
				"fiscal_year",
				"month",
				{"AVG": "overall_score", "as": "avg_score"},
				{"COUNT": "*", "as": "submitted_count"},
			],
			group_by="fiscal_year, month",
		)
		return {
			KpiMonth(row.fiscal_year, row.month): {
				"avg_score": flt(row.avg_score, 2),
				"submitted_count": row.submitted_count,
			}
			for row in rows
		}


def get_distribution(scores: list[float]) -> dict[str, int]:
	counts = {band: 0 for band, _floor in BANDS}
	for score in scores:
		counts[next(band for band, floor in BANDS if score >= floor)] += 1
	return counts


def mean(values: list[float]) -> float | None:
	return round(sum(values) / len(values), 2) if values else None

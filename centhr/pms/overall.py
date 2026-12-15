"""The overall score of a month or a quarter: the KPI score and the 360 score together."""

import frappe
from frappe.utils import flt

from centhr.pms import employees
from centhr.pms.period import QUARTERS, KpiMonth, get_months_ending, quarter_of
from centhr.pms.scoring import find_band_row, overall_score, review_score

SCOPE = ("company", "department", "designation", "employee")


class OverallScores:
	"""One row per active employee the user may see. For a month, the KPI score is that month's and
	the 360 score is its quarter's; for a quarter, the KPI score is the average of its months.
	Only submitted KPI Results and submitted reviews count."""

	def __init__(
		self,
		fiscal_year: str,
		quarter: str | None = None,
		month: str | None = None,
		company: str | None = None,
		department: str | None = None,
		designation: str | None = None,
		employee: str | None = None,
	):
		self.fiscal_year = fiscal_year
		self.months = [month] if month else list(QUARTERS[quarter])
		self.quarter = quarter_of(month) if month else quarter
		self.scope = (company, department, designation, employee)
		self.settings = {}

	def get_rows(self) -> list[dict]:
		return self.get_rows_of(employees.get_employees(*self.scope))

	def get_rows_of(self, staff: list) -> list[dict]:
		names = [employee.name for employee in staff]
		kpi_scores = self.get_kpi_scores(names)
		reviews = get_review_scores(names, self.fiscal_year, self.quarter)
		return [
			{"sl_no": number, **self.make_row(e, kpi_scores.get(e.name), reviews.get(e.name))}
			for number, e in enumerate(staff, start=1)
		]

	def get_kpi_scores(self, names: list[str]) -> dict[str, float]:
		if not names:
			return {}
		results = frappe.get_all(
			"KPI Result",
			filters={
				"employee": ["in", names],
				"fiscal_year": self.fiscal_year,
				"month": ["in", self.months],
				"docstatus": 1,
			},
			fields=["employee", "overall_score"],
		)
		by_employee = {}
		for result in results:
			by_employee.setdefault(result.employee, []).append(flt(result.overall_score))
		return {employee: round(sum(scores) / len(scores), 2) for employee, scores in by_employee.items()}

	def make_row(self, employee, kpi_score: float | None, review: dict | None) -> dict:
		review = review or {"score": None, "done": 0, "total": 0}
		settings = self.get_settings(employee.company)
		score = overall_score(kpi_score, review["score"], settings) if settings else None
		band = find_band_row(score, settings.overall_score) if score is not None else None
		return {
			**employee,
			"employee": employee.name,
			"kpi_score": kpi_score,
			"review_score": review["score"],
			"reviews_done": review["done"],
			"reviews_total": review["total"],
			"overall_score": score,
			"overall_remark": band.remark if band else None,
		}

	def get_settings(self, company: str):
		"""None for a company that has no PMS Settings yet; its employees then have no overall score."""
		if company not in self.settings:
			exists = frappe.db.exists("PMS Settings", company)
			self.settings[company] = frappe.get_cached_doc("PMS Settings", company) if exists else None
		return self.settings[company]


def get_score_of(employee: str, fiscal_year: str, quarter: str) -> dict | None:
	"""One employee's row, whoever is logged in: the reviewer who completes the quarter may not see it."""
	staff = frappe.get_all("Employee", filters={"name": employee}, fields=["name", "employee_name", "company"])
	rows = OverallScores(fiscal_year, quarter).get_rows_of(staff)
	return rows[0] if rows else None


def get_review_scores(names: list[str], fiscal_year: str, quarter: str) -> dict[str, dict]:
	"""Each employee's 360 score of the quarter from the reviews received so far, with how many of
	the reviews asked for are in."""
	if not names:
		return {}
	allocations = frappe.get_all(
		"PMS Form Allocation",
		filters={
			"reviewee": ["in", names],
			"fiscal_year": fiscal_year,
			"quarter": quarter,
			"docstatus": 1,
		},
		fields=["name", "reviewee", "status"],
	)
	reviews = frappe.get_all(
		"PMS Question Form",
		filters={"pms_form_allocation": ["in", [a.name for a in allocations]], "docstatus": 1},
		fields=["reviewee", "relationship_type", "rating_score", "superior_weight", "peers_weight"],
	)

	scores = {}
	for allocation in allocations:
		entry = scores.setdefault(allocation.reviewee, {"score": None, "done": 0, "total": 0, "reviews": []})
		entry["total"] += 1
		entry["done"] += int(allocation.status == "Completed")
	for review in reviews:
		weight = review.peers_weight if review.relationship_type == "Peers" else review.superior_weight
		scores[review.reviewee]["reviews"].append((review.rating_score, weight))
	for entry in scores.values():
		entry["score"] = review_score(entry.pop("reviews"))
	return scores


def get_overall_trend(fiscal_year: str, month: str, scope: tuple, count: int = 6) -> list[dict]:
	"""The average overall score of the employees in `scope` in each of the last `count` months,
	oldest first, ending with `month`. Only employees with both scores count."""
	trend = []
	for label, period in get_months_ending(KpiMonth(fiscal_year, month), count):
		rows = (
			OverallScores(
				period.fiscal_year, month=period.month, **dict(zip(SCOPE, scope, strict=True))
			).get_rows()
			if period
			else []
		)
		scores = [row["overall_score"] for row in rows if row["overall_score"] is not None]
		trend.append(
			{
				"label": label,
				"avg_score": round(sum(scores) / len(scores), 2) if scores else None,
				"scored_count": len(scores),
			}
		)
	return trend

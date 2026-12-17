"""Whitelisted methods of the PMS pages in the CentHR UI."""

import frappe
from frappe import _

from centhr.pms import (
	employees,
	export,
	kpi,
	notifications,
	overall,
	peers,
	permissions,
	reminders,
	review,
	reviewer,
	score_sheet,
	submission_status,
)
from centhr.pms.company_access import check_company
from centhr.pms.kpi_dashboard import TREND_CHOICES, KpiOverview
from centhr.pms.notice import Person
from centhr.pms.overall import OverallScores
from centhr.pms.period import QUARTERS, KpiMonth


@frappe.whitelist(methods=["POST"])
def create_kpi_templates(
	fiscal_year: str, month: str, department: str, items: list[dict] | str, designation: str | None = None
) -> dict:
	"""Give every active employee of a department (or of one designation in it) the same KPIs for a month."""
	frappe.has_permission(kpi.TEMPLATE, "create", throw=True)
	frappe.has_permission("Department", "read", doc=department, throw=True)
	check_company(frappe.db.get_value("Department", department, "company"))

	items = frappe.parse_json(items) if isinstance(items, str) else items
	if not items:
		frappe.throw(_("Add at least one KPI."))
	return kpi.DepartmentTemplates(KpiMonth(fiscal_year, month), department, items, designation).create()


@frappe.whitelist(methods=["POST"])
def copy_kpi_templates(company: str) -> dict:
	"""Prepare this month's draft KPI Templates of a company from last month's, as the scheduler does on the 27th."""
	frappe.has_permission(kpi.TEMPLATE, "create", throw=True)
	check_company(company)

	copy = kpi.MonthlyCopy(company)
	return {"created": copy.run(), "month": copy.month.label, "source": copy.source.label}


@frappe.whitelist()
def get_latest_kpi_month() -> dict | None:
	"""The newest month that has KPI Templates; None before the first template exists."""
	month = kpi.get_latest_month()
	return {"fiscal_year": month.fiscal_year, "month": month.month} if month else None


@frappe.whitelist()
def get_pms_filter_options(
	company: str | None = None, department: str | None = None, designation: str | None = None
) -> dict:
	"""The designations and employees the dashboards' filters offer for a department."""
	return employees.get_filter_options(company, department, designation)


@frappe.whitelist()
def get_kpi_overview(
	fiscal_year: str,
	month: str,
	company: str | None = None,
	department: str | None = None,
	designation: str | None = None,
	employee: str | None = None,
	trend_months: int = 6,
) -> dict:
	"""KPI Dashboard: every employee in scope with their KPI Result of the month, the counts, the
	score bands and the trend of the months before. A line manager sees their direct reports."""
	return KpiOverview(
		fiscal_year, month, company, department, designation, employee, frappe.utils.cint(trend_months)
	).run()


@frappe.whitelist()
def export_kpi_overview(
	fiscal_year: str,
	month: str,
	file_type: str,
	company: str | None = None,
	department: str | None = None,
	designation: str | None = None,
	employee: str | None = None,
):
	"""The KPI Dashboard's table, as it is filtered, as an Excel or PDF file."""
	rows = KpiOverview(fiscal_year, month, company, department, designation, employee).get_rows()
	for row in rows:
		row["status"] = _("Submitted") if row["kpi_submitted"] else _("Pending")
	export.download(
		f"KPI Dashboard {month} {fiscal_year}",
		{
			_("Fiscal Year"): fiscal_year,
			_("Month"): month,
			_("Company"): company,
			_("Department"): department,
			_("Designation"): designation,
			_("Employee"): employee,
		},
		[
			(_("Employee Code"), "employee"),
			(_("Employee Name"), "employee_name"),
			(_("Department"), "department"),
			(_("Designation"), "designation"),
			(_("Status"), "status"),
			(_("KPI Score"), "overall_score"),
			(_("Remark"), "remark"),
		],
		rows,
		file_type,
	)


@frappe.whitelist(methods=["POST"])
def run_peer_mapping(company: str) -> dict:
	"""Create and refresh the peer mappings of a company, as the scheduler does on the 1st and 16th."""
	frappe.has_permission(peers.MAPPING, "write", throw=True)
	check_company(company)
	return peers.PeerMapping(company).run()


@frappe.whitelist()
def suggest_peers(employee: str) -> list[dict]:
	"""The peers a new mapping opens with once its employee is chosen. HR can change them."""
	frappe.has_permission(peers.MAPPING, "create", throw=True)
	frappe.has_permission("Employee", "read", doc=employee, throw=True)
	return peers.suggest_peers(employee)


@frappe.whitelist(methods=["POST"])
def set_peer_mapping_lock(employee: str, locked: bool | int) -> bool:
	"""Lock a mapping HR has checked, or unlock it to change it."""
	mapping = frappe.get_doc(peers.MAPPING, employee)
	mapping.check_permission("write")
	mapping.set_lock(bool(int(locked)))
	return bool(mapping.locked)


# 360 review


@frappe.whitelist(methods=["POST"])
def submit_360_departments(name: str, departments: list[str] | str | None = None) -> int:
	"""Make the weights of these departments of a 360 setup final; without departments, of all of them."""
	return frappe.get_doc("PMS 360 Degree", name).submit_departments(parse(departments) if departments else None)


@frappe.whitelist(methods=["POST"])
def reopen_360_department(name: str, department: str) -> None:
	frappe.get_doc("PMS 360 Degree", name).reopen_department(department)


@frappe.whitelist(methods=["POST"])
def create_questionnaires(
	company: str,
	fiscal_year: str,
	quarter: str,
	questions: list[dict] | str,
	departments: list[str] | str | None = None,
	designation: str | None = None,
	preview: bool | int = False,
	employee: str | None = None,
) -> dict:
	"""Create PMS Form: give the questions to the eligible employees, or to one employee. With `preview`, only report who
	would get them and who is skipped, and why."""
	frappe.has_permission(review.QUESTIONNAIRE, "create", throw=True)
	check_company(company)
	builder = review.QuestionnaireBuilder(
		company, fiscal_year, quarter, parse(questions), parse(departments), designation, employee
	)
	return builder.run(preview=bool(int(preview)))


@frappe.whitelist()
def get_questionnaires(
	fiscal_year: str, quarter: str, company: str | None = None, department: str | None = None
) -> list[dict]:
	"""Form Dashboard: the quarter's questionnaires with their number of questions and reviews."""
	filters = {"fiscal_year": fiscal_year, "quarter": quarter}
	if company:
		filters["company"] = company
	if department:
		filters["department"] = department
	rows = frappe.get_list(
		review.QUESTIONNAIRE,
		filters=filters,
		fields=["name", "employee", "employee_name", "company", "department", "status"],
		order_by="employee_name asc",
		limit=0,
	)
	names = [row.name for row in rows]
	questions = count_by("PMS Questionnaire List", "parent", {"parent": ["in", names]})
	asked = count_by(review.ALLOCATION, "form_reference", {"form_reference": ["in", names], "docstatus": 1})
	done = count_by(
		review.ALLOCATION,
		"form_reference",
		{"form_reference": ["in", names], "docstatus": 1, "status": "Completed"},
	)
	return [
		{
			**row,
			"questions": questions.get(row.name, 0),
			"reviews_total": asked.get(row.name, 0),
			"reviews_done": done.get(row.name, 0),
		}
		for row in rows
	]


@frappe.whitelist(methods=["POST"])
def close_questionnaires(names: list[str] | str) -> dict:
	"""Close questionnaires and ask their reviewers. Returns the ones closed and the ones that failed."""
	return review.close_questionnaires(parse(names))


@frappe.whitelist(methods=["POST"])
def reopen_questionnaire(name: str) -> None:
	review.reopen_questionnaire(name)


@frappe.whitelist()
def get_review_status(
	fiscal_year: str, quarter: str, company: str | None = None, department: str | None = None
) -> list[dict]:
	"""Form Submission Status: every review asked for in the quarter, whether it is in and its rating."""
	filters = {"fiscal_year": fiscal_year, "quarter": quarter}
	if company:
		filters["company"] = company
	if department:
		filters["department"] = department
	return submission_status.get_review_status(filters)


@frappe.whitelist()
def get_my_reviews() -> list[dict]:
	"""The reviews the logged-in employee is asked to give."""
	employee = permissions.get_employee(frappe.session.user)
	return reviewer.get_my_reviews(employee) if employee else []


@frappe.whitelist()
def get_feedback_home() -> dict:
	"""The 360 Feedback page of the logged-in employee. Open to every employee: the reviews are their own."""
	return reviewer.get_feedback_home(permissions.get_employee(frappe.session.user))


@frappe.whitelist()
def get_review_form(allocation: str) -> dict:
	return reviewer.get_review_form(allocation, permissions.get_employee(frappe.session.user))


@frappe.whitelist(methods=["POST"])
def submit_review(allocation: str, answers: list[dict] | str, remarks: str | None = None) -> str:
	"""Submit the logged-in employee's review. Only the reviewer named on the allocation can."""
	employee = permissions.get_employee(frappe.session.user)
	return reviewer.submit_review(allocation, employee, parse(answers), remarks)


# Results


@frappe.whitelist()
def get_overall_scores(
	fiscal_year: str,
	quarter: str | None = None,
	month: str | None = None,
	company: str | None = None,
	department: str | None = None,
	designation: str | None = None,
	employee: str | None = None,
) -> list[dict]:
	"""Overall Score Dashboard: KPI score, 360 score and overall score of a month or a quarter."""
	if not quarter and not month:
		frappe.throw(_("Choose a month or a quarter."))
	return OverallScores(fiscal_year, quarter, month, company, department, designation, employee).get_rows()


@frappe.whitelist()
def get_overall_trend(
	fiscal_year: str,
	quarter: str | None = None,
	month: str | None = None,
	company: str | None = None,
	department: str | None = None,
	designation: str | None = None,
	employee: str | None = None,
	trend_months: int = 6,
) -> list[dict]:
	"""The average overall score of each of the last months, ending with the month, or with the
	last month of the quarter."""
	count = frappe.utils.cint(trend_months)
	if count not in TREND_CHOICES:
		count = 6
	last = month or (QUARTERS[quarter][-1] if quarter in QUARTERS else None)
	if not last:
		frappe.throw(_("Choose a month or a quarter."))
	return overall.get_overall_trend(fiscal_year, last, (company, department, designation, employee), count)


@frappe.whitelist()
def export_overall_scores(
	fiscal_year: str,
	file_type: str,
	quarter: str | None = None,
	month: str | None = None,
	company: str | None = None,
	department: str | None = None,
	designation: str | None = None,
	employee: str | None = None,
):
	"""The Overall Score Dashboard's table, as it is filtered, as an Excel or PDF file."""
	rows = get_overall_scores(fiscal_year, quarter, month, company, department, designation, employee)
	export.download(
		f"Overall Score Dashboard {month or quarter} {fiscal_year}",
		{
			_("Fiscal Year"): fiscal_year,
			_("Month"): month,
			_("Quarter"): None if month else quarter,
			_("Company"): company,
			_("Department"): department,
			_("Designation"): designation,
			_("Employee"): employee,
		},
		[
			(_("SL. No"), "sl_no"),
			(_("Employee Code"), "employee"),
			(_("Employee Name"), "employee_name"),
			(_("Department"), "department"),
			(_("Designation"), "designation"),
			(_("KPI Score"), "kpi_score"),
			(_("360 Score"), "review_score"),
			(_("Overall Score"), "overall_score"),
			(_("Overall Remark"), "overall_remark"),
		],
		rows,
		file_type,
	)


@frappe.whitelist(methods=["POST"])
def generate_score_sheets(company: str, fiscal_year: str, quarter: str) -> dict:
	"""Draft Score Sheets for the employees of the company who have an overall score for the quarter."""
	frappe.has_permission(score_sheet.SCORE_SHEET, "create", throw=True)
	check_company(company)
	return score_sheet.generate(company, fiscal_year, quarter)


@frappe.whitelist(methods=["POST"])
def set_score_sheet_increment(name: str, percent: float | None = None) -> None:
	"""HR's own increment for one employee; without a percent, the one the increment bands give."""
	frappe.get_doc(score_sheet.SCORE_SHEET, name).set_increment(percent)


@frappe.whitelist(methods=["POST"])
def decide_score_sheets(names: list[str] | str, decision: str) -> int:
	"""Approve (submit) or reject Score Sheets."""
	if decision not in ("approve", "reject"):
		frappe.throw(_("Unknown decision {0}.").format(decision))
	names = parse(names)
	for name in names:
		sheet = frappe.get_doc(score_sheet.SCORE_SHEET, name)
		if decision == "approve":
			sheet.submit()
		else:
			sheet.check_permission("write")
			sheet.reject()
	return len(names)


# Notices


@frappe.whitelist(methods=["POST"])
def send_notice(company: str, notice: str, fiscal_year: str | None = None, quarter: str | None = None) -> int:
	"""Send one of the PMS notices now. Returns how many people it went to."""
	frappe.has_permission("PMS Settings", "write", throw=True)
	check_company(company)
	if notice in (reminders.FIRST, reminders.FINAL, reminders.FREEZE):
		return reminders.KpiCalendar(company).send(notice)
	if notice == "kpi_missing":
		return reminders.QuarterNotices(company, fiscal_year, quarter).send_kpi_missing()
	if notice == "forms_ready":
		return reminders.QuarterNotices(company, fiscal_year, quarter).send_forms_ready()
	frappe.throw(_("Unknown notice {0}.").format(notice))


@frappe.whitelist(methods=["POST"])
def send_me_skipped_employees(company: str, fiscal_year: str, quarter: str, skipped: list[dict] | str) -> int:
	"""Create PMS Form: the employees it leaves out, to the HR user who is creating the forms."""
	frappe.has_permission(review.QUESTIONNAIRE, "create", throw=True)
	check_company(company)
	user = frappe.session.user
	me = Person(user, frappe.db.get_value("User", user, "email"))
	return notifications.employees_skipped(company, fiscal_year, quarter, parse(skipped), [me])


def parse(value):
	return frappe.parse_json(value) if isinstance(value, str) else value


def count_by(doctype: str, field: str, filters: dict) -> dict[str, int]:
	rows = frappe.get_all(
		doctype, filters=filters, fields=[field, {"COUNT": "*", "as": "count"}], group_by=field
	)
	return {row[field]: row["count"] for row in rows}

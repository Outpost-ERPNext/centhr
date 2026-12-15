"""The PMS notices that follow from what someone just did. Those that follow the calendar are in
`reminders`."""

import frappe
from frappe import _
from frappe.utils import escape_html, flt

from centhr.pms.notice import Notice, Person, get_hr, get_hrbps, make_table
from centhr.pms.overall import get_score_of

KPI_FIELDS = ("kpi", "uom", "target", "weight", "polarity")


def kpi_template_saved(template) -> None:
	"""A draft with new or changed KPIs: the employee, their line manager and their HRBP see them."""
	before = template.get_doc_before_save()
	if template.docstatus != 0 or template.flags.quiet:
		return
	if before and kpis_of(before) == kpis_of(template):
		return
	rows = [(row.kpi, row.uom, flt(row.target), f"{flt(row.weight):g}%", row.polarity) for row in template.items]
	Notice(
		template.company,
		_("KPIs of {0} for {1} {2}").format(template.employee_name, template.month, template.fiscal_year),
		_("These KPIs are set for {0}.").format(escape_html(template.employee_name))
		+ make_table([_("KPI"), _("UOM"), _("Target"), _("Weight"), _("Polarity")], rows),
		f"pms/kpi-templates/{template.name}",
		(template.doctype, template.name),
	).send([*employee_and_manager(template), *get_hrbps(template.company, template.employee)])


def kpi_result_created(result) -> None:
	"""The line manager is asked to fill it in; the HRBP sees the whole table."""
	notice = kpi_result_notice(result, _("KPI Result of {0} for {1} is ready to fill in"), full=True)
	manager = frappe.db.get_value("Employee", result.employee, "reports_to")
	notice.send([*people(manager), *get_hrbps(result.company, result.employee)])


def kpi_result_submitted(result) -> None:
	"""The employee and line manager get the score only, the HRBP the whole table."""
	subject = _("KPI Result of {0} for {1} is submitted")
	kpi_result_notice(result, subject, full=False).send(employee_and_manager(result))
	kpi_result_notice(result, subject, full=True).send(get_hrbps(result.company, result.employee))


def kpi_result_notice(result, subject: str, full: bool) -> Notice:
	period = f"{result.month} {result.fiscal_year}"
	message = ""
	if result.docstatus == 1:
		message = "<p>{}</p>".format(
			_("KPI score: {0} ({1})").format(flt(result.overall_score, 2), escape_html(result.remark or ""))
		)
	if full:
		rows = [
			(row.kpi, flt(row.target), _("N/A") if row.not_measured else flt(row.achieved), flt(row.weight))
			for row in result.items
		]
		message += make_table([_("KPI"), _("Target"), _("Achieved"), _("Weight")], rows)
	return Notice(
		result.company,
		subject.format(result.employee_name, period),
		message,
		f"pms/kpi-results/{result.name}",
		(result.doctype, result.name),
	)


def review_asked(allocation) -> None:
	period = f"{allocation.quarter} {allocation.fiscal_year}"
	Notice(
		allocation.company,
		_("Review {0} for {1}").format(allocation.reviewee_name, period),
		_("You are asked to give the 360 review of {0} as their {1}. Rate every question from 1 to 5.").format(
			escape_html(allocation.reviewee_name),
			_("line manager") if allocation.relationship_type == "Line Manager" else _("peer"),
		),
		f"pms/reviews/{allocation.name}",
		(allocation.doctype, allocation.name),
	).send(people(allocation.reviewer))


def review_submitted(review) -> None:
	"""The last review of the quarter is in: the reviewee gets their scores."""
	row = get_score_of(review.reviewee, review.fiscal_year, review.quarter)
	if not row or row["reviews_done"] < row["reviews_total"]:
		return
	overall = row["overall_score"]
	Notice(
		review.company,
		_("Your performance review of {0} {1} is complete").format(review.quarter, review.fiscal_year),
		make_table(
			[_("360 Score"), _("Overall Score"), _("Remark")],
			[
				(
					row["review_score"],
					_("Not available yet") if overall is None else overall,
					row["overall_remark"] or _("No Remark"),
				)
			],
		),
		"pms/overall-scores",
	).send(people(review.reviewee))


def peer_mapping_finished(company: str) -> None:
	"""HR gets the employees whose line manager left, as nobody reviews them from above."""
	rows = frappe.get_all(
		"Employee",
		filters={"company": company, "status": "Active", "reports_to": ["is", "set"]},
		fields=["name", "employee_name", "department", "reports_to"],
		order_by="employee_name asc",
	)
	managers = {row.reports_to for row in rows}
	left = {
		row.name: row.employee_name
		for row in frappe.get_all(
			"Employee",
			filters={"name": ["in", list(managers)], "status": ["!=", "Active"]},
			fields=["name", "employee_name"],
		)
	}
	without = [(r.name, r.employee_name, r.department, left[r.reports_to]) for r in rows if r.reports_to in left]
	if not without:
		return
	Notice(
		company,
		_("{0}: employees whose line manager left: {1}").format(company, len(without)),
		_("Give them a new line manager, or only their peers review them.")
		+ make_table([_("Employee"), _("Name"), _("Department"), _("Line Manager")], without),
		"pms/relationships",
	).send(get_hr(company))


def employees_skipped(company: str, fiscal_year: str, quarter: str, skipped: list[dict], to: list[Person]) -> int:
	"""Create PMS Form left these employees out."""
	rows = [(row["employee"], row["employee_name"], row["reason"]) for row in skipped]
	return Notice(
		company,
		_("{0}: employees left out of the {1} {2} review: {3}").format(
			company, quarter, fiscal_year, len(rows)
		),
		make_table([_("Employee"), _("Name"), _("Why")], rows),
		"pms/create-form",
	).send(to)


def kpis_of(template) -> list[tuple]:
	numbers = ("target", "weight")
	return [
		tuple(flt(row.get(f)) if f in numbers else row.get(f) for f in KPI_FIELDS) for row in template.items
	]


def employee_and_manager(doc) -> list[Person]:
	return people(doc.employee, frappe.db.get_value("Employee", doc.employee, "reports_to"))


def people(*employees: str | None) -> list[Person]:
	return [Person.employee(employee) for employee in employees if employee]

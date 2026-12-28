import frappe
from frappe import _

from centhr.api.payroll_run import (
	NobodyWaitingError,
	PartlyGeneratedError,
	PayrollGenerator,
	PayrollRun,
	get_cost_center,
)
from centhr.payroll_dashboard import confidential
from centhr.payroll_dashboard.advances import recover_overdue_advances
from centhr.payroll_dashboard.auto_attendance import mark_for_payroll
from centhr.payroll_dashboard.permissions import check_may_act_for

BATCH_SAVEPOINT = "generate_batch"


@frappe.whitelist()
def get_payroll_runs(start_date: str, end_date: str, company: str | None = None) -> list[dict]:
	"""The period's payroll entries, each with the step it waits for. Without a company, every company's."""
	names = frappe.get_list(
		"Payroll Entry",
		filters={
			**({"company": company} if company else {}),
			"start_date": [">=", start_date],
			"end_date": ["<=", end_date],
			"docstatus": ["!=", 2],
		},
		order_by="creation desc",
		pluck="name",
	)
	return [PayrollRun(name).summary() for name in names]


@frappe.whitelist(methods=["POST"])
def generate_payroll(
	company: str, start_date: str, end_date: str, batch: str = "Regular", cost_center: str | None = None
) -> dict:
	"""Creates and submits the monthly Payroll Entries of a batch for the period: the Regular batch, the
	Exited batch for employees who left in it, or a confidential batch. A batch gets one entry per payroll
	payable account, currency and department of its employees. On submit, HRMS creates the draft salary slips
	(in a background job for more than 30 employees).

	First, employees on an auto-attendance salary structure are marked Present on their unmarked days, and
	a company that recovers advances in payroll gets the overdue ones scheduled, so the new slips count
	both. They are committed first: HRMS rolls back all it has not committed when a salary slip fails.
	Returns the first entry's run with `runs`, the names of all entries created. `cost_center` is the
	one chosen when CentHr Settings names none for the company."""
	check_may_act_for("Payroll Entry", "create", company)
	confidential.check_may_use(company, batch)
	# Asked for before anything is marked or committed
	cost_center = get_cost_center(company, cost_center)
	attendance = mark_for_payroll(company, start_date, end_date)
	recovered = recover_overdue_advances(company, end_date) if batch == "Regular" else []
	commit()
	try:
		names = PayrollGenerator(company, start_date, end_date, batch, cost_center).generate()
	except PartlyGeneratedError:
		# The entries made before the error stay; the error names them
		commit()
		raise
	return {
		**PayrollRun(names[0]).summary(),
		"runs": names,
		"advances_recovered": len(recovered),
		"attendance_marked": attendance.get("created", 0) + attendance.get("upgraded", 0),
	}


@frappe.whitelist(methods=["POST"])
def generate_payroll_batches(
	company: str, start_date: str, end_date: str, cost_center: str | None = None
) -> dict:
	"""Generates every batch of the period that has someone waiting, in one go: Regular, Exited and each
	confidential batch the user may run. A batch with nobody waiting is skipped, and one that fails does not
	stop the others. Attendance is marked and overdue advances are scheduled once, before the first batch,
	and committed: HRMS rolls back all it has not committed when a salary slip fails. A batch that fails
	after some of its entries were made keeps them, and its outcome lists them with the error."""
	check_may_act_for("Payroll Entry", "create", company)
	cost_center = get_cost_center(company, cost_center)
	attendance = mark_for_payroll(company, start_date, end_date)
	recovered = recover_overdue_advances(company, end_date)
	commit()
	batches = [
		*confidential.STANDARD_BATCHES,
		*dict.fromkeys(confidential.get_visible_batches(company).values()),
	]
	outcomes = []
	for batch in batches:
		frappe.db.savepoint(BATCH_SAVEPOINT)
		try:
			outcomes.append(
				{
					"batch": batch,
					"runs": PayrollGenerator(company, start_date, end_date, batch, cost_center).generate(),
				}
			)
			# Each batch stands on its own, as HRMS's own background jobs do
			commit()
		except PartlyGeneratedError as e:
			commit()
			outcomes.append(
				{"batch": batch, "runs": e.payroll_entries, "error": frappe.utils.strip_html(str(e))}
			)
		except Exception as e:
			rollback_batch()
			key = "skipped" if isinstance(e, NobodyWaitingError) else "error"
			outcomes.append({"batch": batch, key: frappe.utils.strip_html(str(e))})
	frappe.clear_messages()
	return {
		"outcomes": outcomes,
		"advances_recovered": len(recovered),
		"attendance_marked": attendance.get("created", 0) + attendance.get("upgraded", 0),
	}


@frappe.whitelist(methods=["POST"])
def run_payroll_step(payroll_entry: str, step: str, payment_account: str | None = None) -> dict:
	"""Runs one step of a payroll run and returns the run as it is now."""
	PayrollRun(payroll_entry).run_step(step, payment_account)
	return PayrollRun(payroll_entry).summary()


@frappe.whitelist(methods=["POST"])
def fill_payroll_employees(payroll_entry: str) -> list[dict] | None:
	"""Fills a draft Payroll Entry's employees and saves it, as the "Get Employees" button does in Desk.
	Returns the employees with unmarked attendance when the entry validates attendance."""
	doc = frappe.get_doc("Payroll Entry", payroll_entry)
	doc.check_permission("write")
	if doc.docstatus != 0:
		frappe.throw(_("Employees can only be fetched for a draft Payroll Entry."))
	unmarked = doc.fill_employee_details()
	doc.save()
	return unmarked


def commit() -> None:
	"""Tests run in one transaction that is rolled back at their end."""
	if not frappe.in_test:
		frappe.db.commit()  # nosemgrep


def rollback_batch() -> None:
	"""Undo the failed batch. HRMS commits when it creates few slips right away; what it committed stays."""
	try:
		frappe.db.rollback(save_point=BATCH_SAVEPOINT)
	except Exception:
		frappe.db.rollback()

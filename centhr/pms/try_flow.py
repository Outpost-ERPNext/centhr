# Copyright (c) 2026, Outpost Work LLP and contributors
# For license information, please see license.txt

"""Walks one team through the PMS flow, up to the 360 review forms, to try CentHR on a test site.

For a line manager and up to three of their direct reports in one department, it does what HR would
do on the screens, in the same order, through CentHR's own code:

1. KPI Templates for the month, submitted (each makes its draft KPI Result).
2. The KPI Results filled in and submitted.
3. Peer mapping (PMS Employee Relationship) for the team.
4. Questions in the question bank.
5. The 360 setup of the quarter, with the department in it.
6. A questionnaire per employee with the questions (Create PMS Form, Form Dashboard).
7. The questionnaires closed, which asks each employee's line manager and peers for a review.

It then lists who has to review whom: log in as one of them, open CentHR > My Reviews and give the
review. Records that exist already are reused, so it can run again: a questionnaire that is open
again is closed, with the peers the mapping finds now.

With 'logins': True, each team member without a user gets a test login (<employee id>@centhr.test,
role Employee) with the 'password' given, linked as the employee's User ID. Only the team gets one,
never a reviewer outside it.

    bench --site centhr.com execute centhr.pms.try_flow.run --kwargs "{'company': 'MPLIFY Limited', 'department': 'Test Dept - MPL'}"

That is a dry run: it shows what it would do and rolls it back. Add 'commit': True to keep it.
Other keys: 'manager' (an Employee ID), 'fiscal_year', 'month' (Jan to Dec), 'logins' and
'password', and 'sync': True to also send the records to the company site when "Send PMS Records"
is ticked for it.
"""

import frappe

KPIS = [
	{"kpi": "Tasks completed", "uom": "Count", "target": 100, "weight": "40", "polarity": "Positive"},
	{"kpi": "Customer complaints", "uom": "Count", "target": 5, "weight": "30", "polarity": "Negative"},
	{"kpi": "Reports on time", "uom": "Percent", "target": 100, "weight": "30", "polarity": "Positive"},
]
QUESTIONS = [
	("Works well with the team and shares knowledge.", "Teamwork"),
	("Communicates clearly and on time.", "Communication"),
	("Takes ownership of their work and its results.", "Ownership"),
]
WEIGHTS = {"superior_weight": 60, "peers_weight": 40}
MAX_REPORTS = 3
LOGIN_DOMAIN = "centhr.test"


class Stop(Exception):
	"""The flow cannot go on; the message says why."""


def run(
	company: str,
	department: str,
	manager: str | None = None,
	fiscal_year: str | None = None,
	month: str | None = None,
	commit: bool = False,
	sync: bool = False,
	logins: bool = False,
	password: str | None = None,
) -> None:
	"""Walk one team through the PMS flow. Without `commit` everything is rolled back."""
	frappe.set_user("Administrator")
	args = frappe._dict(
		company=company,
		department=department,
		manager=manager,
		fiscal_year=fiscal_year,
		month=month,
		sync=sync,
		logins=logins,
		password=password,
	)
	try:
		Flow(args).run()
	except Stop as e:
		frappe.db.rollback()
		say(f"\nStopped: {e}")
		return
	except Exception:
		# bench execute runs a method again when it raises, so the error is shown here instead
		frappe.db.rollback()
		say("\nFailed:\n" + frappe.get_traceback())
		return
	if commit:
		frappe.db.commit()
		say("\nSaved.")
	else:
		frappe.db.rollback()
		say("\nDry run: nothing was saved. Run again with commit set to keep it.")


def say(text: str = ""):
	print(text, flush=True)


class Flow:
	def __init__(self, args):
		from frappe.utils import today

		from centhr.pms.period import KpiMonth, quarter_of

		self.args = args
		self.company = args.company
		self.department = args.department
		month = KpiMonth.of(today(), self.company)
		self.month = KpiMonth(args.fiscal_year or month.fiscal_year, args.month or month.month)
		self.quarter = quarter_of(self.month.month)

	def run(self):
		self.check_inputs()
		if not self.args.sync:
			self.stop_sync()
		self.team = self.pick_team()
		say(f"Month: {self.month.month} {self.month.fiscal_year}, quarter {self.quarter}")
		say(f"Team: {', '.join(f'{e.employee_name} ({e.name})' for e in self.team)}\n")

		self.step("1. KPI UOMs and PMS Settings", self.ensure_masters)
		self.step("2. KPI Templates", self.submit_templates)
		self.step("3. KPI Results", self.submit_results)
		self.step("4. Peer mapping", self.map_peers)
		self.step("5. Question bank", self.ensure_questions)
		self.step("6. 360 setup", self.ensure_360_setup)
		self.step("7. Questionnaires", self.make_questionnaires)
		self.step("8. Close questionnaires", self.close_questionnaires)
		if self.args.logins:
			self.step("9. Test logins", self.make_logins)
		self.report()

	def step(self, title: str, action):
		say(title)
		action()
		say()

	# Inputs

	def check_inputs(self):
		if self.args.logins and not self.args.password:
			raise Stop("give a 'password' for the test logins.")
		if not frappe.db.exists("Company", self.company):
			raise Stop(f"there is no company {self.company!r}.")
		if frappe.db.get_value("Department", self.department, "company") != self.company:
			raise Stop(f"department {self.department!r} is not a department of {self.company}.")
		if not frappe.db.exists("Fiscal Year", self.month.fiscal_year):
			raise Stop(f"there is no fiscal year {self.month.fiscal_year!r}.")

	def stop_sync(self):
		"""No PMS record of this run goes to the company site."""
		from centhr.api.common import pms_sync

		pms_sync.get_pms_targets = lambda company: []
		say("Records stay on this site (run with --sync to send them to the company site).\n")

	def pick_team(self) -> list:
		"""The line manager and up to three of their active direct reports in the department."""
		staff = frappe.get_all(
			"Employee",
			filters={"company": self.company, "department": self.department, "status": "Active"},
			fields=["name", "employee_name", "reports_to", "user_id", "grade"],
			order_by="name asc",
		)
		reports_of = {}
		for employee in staff:
			if employee.reports_to:
				reports_of.setdefault(employee.reports_to, []).append(employee)

		manager = self.args.manager or max(reports_of, key=lambda m: len(reports_of[m]), default=None)
		if not manager or not reports_of.get(manager):
			raise Stop(
				f"no active employee of {self.department} reports to {manager or 'anyone in it'}. "
				"Set Reports To on two or more employees of the department, or choose --manager."
			)
		manager_row = next((e for e in staff if e.name == manager), None) or frappe.db.get_value(
			"Employee", manager, ["name", "employee_name", "reports_to", "user_id", "grade"], as_dict=True
		)
		return [manager_row, *reports_of[manager][:MAX_REPORTS]]

	# 1. Masters

	def ensure_masters(self):
		for uom in {kpi["uom"] for kpi in KPIS}:
			if not frappe.db.exists("KPI UOM", uom):
				frappe.get_doc({"doctype": "KPI UOM", "name1": uom}).insert()
				say(f"  KPI UOM {uom} created")
		if frappe.db.exists("PMS Settings", self.company):
			say(f"  PMS Settings of {self.company} exist, kept as they are")
			return
		frappe.get_doc(
			{
				"doctype": "PMS Settings",
				"company": self.company,
				"overall_kpi_weight": 70,
				"overall__360_weight": 30,
				"kpi_score": [
					{"score": "0-59", "remark": "Needs Improvement"},
					{"score": "60-74", "remark": "Average"},
					{"score": "75-89", "remark": "Good"},
					{"score": "90-100", "remark": "Excellent"},
				],
				"overall_score": [
					{"score": "0-39", "remark": "Poor"},
					{"score": "40-69", "remark": "Average"},
					{"score": "70-89", "remark": "Good"},
					{"score": "90-100", "remark": "Excellent"},
				],
			}
		).insert()
		say(f"  PMS Settings of {self.company} created (KPI 70%, 360 30%)")

	# 2 and 3. KPIs

	def submit_templates(self):
		from centhr.pms import kpi

		for employee in self.team:
			name = self.find("KPI Template", employee.name)
			if not name:
				template = kpi.make_template(self.month, employee.name, KPIS).insert()
				template.submit()
				say(f"  {employee.employee_name}: template {template.name} created and submitted")
				continue
			template = frappe.get_doc("KPI Template", name)
			if template.docstatus == 0:
				template.submit()
				say(f"  {employee.employee_name}: draft template {name} submitted")
			else:
				say(f"  {employee.employee_name}: template {name} was submitted already")

	def submit_results(self):
		for index, employee in enumerate(self.team):
			name = self.find("KPI Result", employee.name)
			if not name:
				template = frappe.get_doc("KPI Template", self.find("KPI Template", employee.name))
				name = template.create_result()
			result = frappe.get_doc("KPI Result", name)
			if result.docstatus == 1:
				say(
					f"  {employee.employee_name}: result {name} was submitted already ({result.overall_score})"
				)
				continue
			# A different score for each employee, so the dashboards show a spread
			for row in result.items:
				row.not_measured = 0
				row.achieved = achieved(row, index)
			result.save()
			result.submit()
			say(
				f"  {employee.employee_name}: result {name} filled in and submitted, score {result.overall_score}"
			)

	def find(self, doctype: str, employee: str) -> str | None:
		return frappe.db.get_value(
			doctype,
			{
				"employee": employee,
				"fiscal_year": self.month.fiscal_year,
				"month": self.month.month,
				"docstatus": ["!=", 2],
			},
			"name",
			order_by="docstatus desc",
		)

	# 4. Peers

	def map_peers(self):
		from centhr.pms.peers import PeerMapping

		mapping = PeerMapping(self.company)
		by_name = {employee.name: employee for employee in mapping.employees}
		for employee in self.team:
			if employee.name in by_name:
				mapping.refresh(by_name[employee.name])
			peers = frappe.get_all(
				"PMS Peers and Subordinates",
				filters={"parent": employee.name, "parenttype": "PMS Employee Relationship"},
				pluck="employee",
			)
			say(f"  {employee.employee_name}: peers {', '.join(peers) or 'none'}")
		if not any(frappe.db.exists("PMS Peers and Subordinates", {"parent": e.name}) for e in self.team):
			say("  Nobody got a peer: only line manager reviews will be asked for.")

	# 5. Questions

	def ensure_questions(self):
		self.questions = []
		for text, trait in QUESTIONS:
			if not frappe.db.exists("PMS Question Trait", trait):
				frappe.get_doc({"doctype": "PMS Question Trait", "question_trait": trait}).insert()
			if not frappe.db.exists("PMS Question", {"question": text}):
				frappe.get_doc(
					{
						"doctype": "PMS Question",
						"question": text,
						"question_head": "Non KPI",
						"is_a_general_question": 1,
					}
				).insert()
				say(f"  question added: {text}")
			self.questions.append({"question": text, "question_trait": trait, "question_head": "Non KPI"})
		say(f"  {len(self.questions)} questions ready")

	# 6. 360 setup

	def ensure_360_setup(self):
		about = {"company": self.company, "fiscal_year": self.month.fiscal_year, "quarter": self.quarter}
		name = frappe.db.get_value("PMS 360 Degree", about, "name")
		setup = (
			frappe.get_doc("PMS 360 Degree", name)
			if name
			else frappe.get_doc({"doctype": "PMS 360 Degree", **about})
		)
		row = next((r for r in setup.departments if r.department == self.department), None)
		if row and row.superior and row.peers:
			setup.submit_departments([self.department])
			say(f"  {self.department} is in the 360 review of {self.quarter} already")
			return
		values = {"department": self.department, "superior": 1, "peers": 1, **WEIGHTS}
		if row:
			row.update(values)
		else:
			setup.append("departments", values)
		setup.save()
		setup.submit_departments([self.department])
		say(f"  {self.department} reviewed by line manager (60%) and peers (40%) in {setup.name}")

	# 7 and 8. Questionnaires

	def make_questionnaires(self):
		from centhr.pms.review import QuestionnaireBuilder

		team = {employee.name for employee in self.team}

		class TeamQuestionnaires(QuestionnaireBuilder):
			"""Create PMS Form for the team only, not for everyone of the department."""

			def get_employees(self):
				return [e for e in super().get_employees() if e.name in team]

		outcome = TeamQuestionnaires(
			self.company, self.month.fiscal_year, self.quarter, self.questions, [self.department]
		).run()
		say(f"  created for {len(outcome.created)}, questions added for {len(outcome.updated)}")
		for skipped in outcome.skipped:
			say(f"  skipped {skipped['employee_name']}: {skipped['reason']}")

	def close_questionnaires(self):
		from centhr.pms.review import close_questionnaires

		open_ones = frappe.get_all(
			"PMS Questionnaire",
			filters={
				"employee": ["in", [e.name for e in self.team]],
				"fiscal_year": self.month.fiscal_year,
				"quarter": self.quarter,
				"status": "Open",
			},
			pluck="name",
		)
		outcome = close_questionnaires(open_ones)
		say(f"  closed {len(outcome.closed)}")
		for failed in outcome.failed:
			say(f"  could not close {failed['questionnaire']}: {failed['error']}")

	# 9. Logins

	def make_logins(self):
		"""A login for each team member who has none. The Employee is changed with set_value, so the
		change is not sent to the company site."""
		for employee in self.team:
			user = frappe.db.get_value("Employee", employee.name, "user_id")
			if user:
				say(f"  {employee.employee_name}: has login {user}")
				continue
			email = f"{employee.name.lower()}@{LOGIN_DOMAIN}"
			if not frappe.db.exists("User", email):
				frappe.get_doc(
					{
						"doctype": "User",
						"email": email,
						"first_name": employee.employee_name,
						"send_welcome_email": 0,
						"new_password": self.args.password,
						"roles": [{"role": "Employee"}],
					}
				).insert(ignore_permissions=True)
			frappe.db.set_value("Employee", employee.name, "user_id", email)
			say(f"  {employee.employee_name}: login {email}")

	# What to do next

	def report(self):
		allocations = frappe.get_all(
			"PMS Form Allocation",
			filters={
				"reviewee": ["in", [e.name for e in self.team]],
				"fiscal_year": self.month.fiscal_year,
				"quarter": self.quarter,
				"docstatus": 1,
			},
			fields=["reviewer", "reviewer_name", "reviewee_name", "relationship_type", "status"],
			order_by="reviewer asc",
		)
		if not allocations:
			say("No review was asked for. See the messages above.")
			return
		say("Reviews to give (log in as the reviewer, then CentHR > My Reviews):")
		users = dict(
			frappe.get_all(
				"Employee",
				filters={"name": ["in", list({a.reviewer for a in allocations})]},
				fields=["name", "user_id"],
				as_list=True,
			)
		)
		for allocation in allocations:
			user = users.get(allocation.reviewer) or "NO USER: link a user to this employee to review"
			say(
				f"  {allocation.reviewer_name} ({allocation.reviewer}, {user}) reviews "
				f"{allocation.reviewee_name} as {allocation.relationship_type}: {allocation.status}"
			)


def achieved(row, index: int) -> float:
	"""Close to the target, a little lower for each next employee; fewer is better for a Negative KPI."""
	target = float(row.target or 0)
	if (row.polarity or "").lower() == "negative":
		return float(min(index + 2, int(target) * 2 or 1))
	return round(target * (0.97 - 0.08 * index), 2)

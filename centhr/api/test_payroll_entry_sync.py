# Copyright (c) 2026, Outpost Work LLP and Contributors
# See license.txt

import html
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from centhr.api import payroll_run
from centhr.api.delete import payroll_entry as delete_sync
from centhr.api.post import journal_entry as journal_sync
from centhr.api.post import payroll_entry as post_sync
from centhr.api.update import payroll_entry as update_sync
from centhr.centhr.doctype.centhr_api_logger.readable_error import get_readable_error

SYNC_MODULES = (post_sync, update_sync, delete_sync)
REJECTION = (
	"frappe.exceptions.ValidationError: Salary Slip already exists for <strong>ORN-1</strong> "
	"for the given dates<br><br>Reference: <a href='/app/salary-slip/1'>Slip/1</a>"
)
BROKEN_PIPE = "BrokenPipeError: [Errno 32] Broken pipe"
OLD_KEY_FIELDS = ("company", "payroll_frequency", "start_date", "end_date", "posting_date")


class FakeTarget(frappe._dict):
	def get_password(self, fieldname):
		return "secret"


class FakeSite:
	"""Stands in for send_request: keeps the target's payroll entries and records every write."""

	def __init__(self):
		self.entries = []
		self.writes = []

	def __call__(self, doc, target, method, url, headers, **kwargs):
		if method == "GET":
			filters = frappe.parse_json(kwargs["params"]["filters"])
			return [entry for entry in self.entries if all(matches(entry, f) for f in filters)]

		self.writes.append(method)
		if method == "POST":
			self.entries.append({**kwargs["json"], "name": f"REMOTE-{len(self.entries) + 1}"})
			return self.entries[-1]

		entry = next(entry for entry in self.entries if url.endswith(entry["name"]))
		if method == "PUT":
			entry.update(kwargs["json"])
		else:
			self.entries.remove(entry)
		return entry


def matches(entry: dict, condition: list) -> bool:
	fieldname, operator, value = condition
	if operator == "is":
		return not entry[fieldname]
	if operator == "in":
		return entry[fieldname] in value
	return (entry[fieldname] == value) == (operator == "=")


def make_entry(name: str, account: str, docstatus: int = 1, department: str | None = "_T Sales"):
	return frappe.get_doc(
		{
			"doctype": "Payroll Entry",
			"name": name,
			"company": "_Test Company",
			"payroll_frequency": "Monthly",
			"start_date": "2026-10-20",
			"end_date": "2026-11-19",
			"posting_date": "2026-11-19",
			"payroll_payable_account": account,
			"currency": "NGN",
			"department": department,
			"docstatus": docstatus,
		}
	)


def make_page(plain_traceback: str, functions: tuple = ("insert", "throw", "errprint")) -> str:
	frames = "".join(
		f'<cite class="filename">"/apps/{function}.py"</cite>,\n line <em class="line">7</em>,\n'
		f' in <code class="function">{function}</code><pre class="line current">call()</pre>'
		for function in functions
	)
	return (
		f"<title>{BROKEN_PIPE}\n // Werkzeug Debugger</title>{frames}"
		f'<textarea cols="50" rows="10" name="code" readonly>{html.escape(plain_traceback)}</textarea>'
	)


def make_traceback(*exceptions: str) -> str:
	divider = "\n\nDuring handling of the above exception, another exception occurred:\n\n"
	return divider.join(
		f'Traceback (most recent call last):\n  File "a.py", line 1, in f\n    call()\n{exception}'
		for exception in exceptions
	)


class TestPayrollEntrySync(IntegrationTestCase):
	def setUp(self):
		self.site = FakeSite()
		self.target = FakeTarget(base_url="http://target.test", api_key="key", company="_Test Company")
		for module in SYNC_MODULES:
			for attribute, value in (
				("send_request", self.site),
				("insert_log", lambda *args, **kwargs: None),
				("get_targets", lambda company: [self.target]),
			):
				patcher = patch.object(module, attribute, value)
				patcher.start()
				self.addCleanup(patcher.stop)

	def get_message(self, module, page: str) -> str:
		error = f"HTTP 500: target server error. {module.get_html_error(page)}"
		return get_readable_error(
			frappe._dict(
				doctypes="Payroll Entry",
				error=error,
				http_status=500,
				endpoint="http://target.test/api",
				api_response=page[:200],
			)
		)

	def create(self, doc):
		post_sync.sync_to_target(doc, post_sync.build_payload(doc), self.target)

	def update(self, doc, key: dict | None = None):
		with patch.object(update_sync.frappe, "get_doc", return_value=doc):
			update_sync.update_payroll_entry(doc.name, key)

	def test_rejection_hidden_by_broken_pipe_is_shown(self):
		page = make_page(make_traceback("KeyError: 'cache'", REJECTION, BROKEN_PIPE))
		for module in SYNC_MODULES:
			self.assertEqual(
				self.get_message(module, page),
				"CentHR rejected the Payroll Entry: Salary Slip already exists for ORN-1 "
				"for the given dates Reference: Slip/1",
			)

	def test_crash_hidden_by_broken_pipe_is_not_called_a_rejection(self):
		page = make_page(make_traceback("TypeError: bad value", BROKEN_PIPE), ("insert", "errprint"))
		self.assertEqual(
			self.get_message(post_sync, page), "The CentHR server had an error: bad value"
		)

	def test_missing_mandatory_fields_are_named(self):
		error = "frappe.exceptions.MandatoryError: [Payroll Entry, HR-PRUN-1]: department, channel"
		page = make_page(make_traceback(error, BROKEN_PIPE), ("insert", "errprint"))
		self.assertEqual(
			self.get_message(post_sync, page),
			"CentHR requires these fields of the Payroll Entry, but they were sent empty: Department, Channel.",
		)

	def test_empty_channel_and_department_are_filled_in(self):
		accounts = frappe._dict(channel="Company Channel")
		doc = make_entry("_T-PRUN-1", "Payable A", department=None)
		for shared, sent in ((["Sales", "Sales"], "Sales"), (["Sales", None], ""), (["Sales", "Audit"], "")):
			doc.set("employees", [{"employee": f"E{n}"} for n, _department in enumerate(shared)])
			for module in (post_sync, update_sync):
				with (
					patch.object(module, "get_payroll_accounts", return_value=accounts),
					patch.object(payroll_run.frappe, "get_all", return_value=list(shared)),
				):
					payload = module.build_payload(doc)
				self.assertEqual((payload["channel"], payload["department"]), ("Company Channel", sent))

	def test_entries_of_two_departments_are_kept_apart(self):
		sales = make_entry("_T-PRUN-1", "Payable A", department="Sales")
		audit = make_entry("_T-PRUN-2", "Payable A", department="Audit")
		self.create(sales)
		self.create(audit)
		self.assertEqual([entry["department"] for entry in self.site.entries], ["Sales", "Audit"])

		audit.docstatus = 2
		self.update(audit)
		self.assertEqual([entry["docstatus"] for entry in self.site.entries], [1, 2])
		snapshot = {fieldname: audit.get(fieldname) for fieldname in delete_sync.KEY_FIELDS}
		delete_sync.delete_payroll_entry({**snapshot, "name": audit.name, "docstatus": 2})
		self.assertEqual([entry["department"] for entry in self.site.entries], ["Sales"])

	def test_cancel_without_a_department_leaves_other_departments_alone(self):
		self.create(make_entry("_T-PRUN-1", "Payable A", department="Sales"))
		self.update(make_entry("_T-PRUN-2", "Payable A", docstatus=2, department=None))
		self.assertEqual([entry["docstatus"] for entry in self.site.entries], [1])

	def test_cancel_with_a_department_the_target_lacks_is_nothing_to_do(self):
		doc = make_entry("_T-PRUN-1", "Payable A", docstatus=2)
		with patch.object(update_sync, "find_target_department", return_value=None):
			self.update(doc)
		self.assertEqual(self.site.writes, [])

	def test_department_is_found_by_its_id_then_by_its_name(self):
		local = frappe._dict(department_name="Accounts", company="MPLIFY")
		by_code = {"name": "Accounts - MPL", "department_name": "ACT", "company": "MPLIFY"}
		by_name = {"name": "Accounts - MP", "department_name": "Accounts", "company": "MPLIFY"}
		elsewhere = {"name": "Accounts - MPL", "department_name": "Accounts", "company": "Other"}
		for module in SYNC_MODULES:
			for remote, expected in (
				([by_name, by_code], "Accounts - MPL"),
				([by_name], "Accounts - MP"),
				([elsewhere], None),
			):
				self.site.entries = remote
				with patch.object(module.frappe.db, "get_value", return_value=local):
					found = module.find_target_department(None, self.target, "", {}, "Accounts - MPL")
				self.assertEqual(found, expected)

	def test_journal_entry_is_linked_to_its_own_payroll_entry(self):
		entries = [
			make_entry("_T-PRUN-1", "Payable A", department="Sales"),
			make_entry("_T-PRUN-2", "Payable A", department="Audit"),
			make_entry("_T-PRUN-3", "Payable B", department="Sales"),
		]
		for entry in entries:
			self.create(entry)
		unsent = make_entry("_T-PRUN-4", "Payable B", department="Audit")

		def find(entry):
			with (
				patch.object(journal_sync, "send_request", self.site),
				patch.object(journal_sync, "insert_log"),
				patch.object(journal_sync.frappe, "get_doc", return_value=entry),
			):
				return journal_sync.find_target_payroll_entry(None, self.target, "", {}, entry.name)

		self.assertEqual([find(entry) for entry in entries], ["REMOTE-1", "REMOTE-2", "REMOTE-3"])
		with self.assertRaises(journal_sync.CentHRSyncError):
			find(unsent)

	def test_journal_rows_are_split_by_employee_when_they_add_up(self):
		rows = [
			{"account": "Pay", "debit_in_account_currency": 300.0, "credit_in_account_currency": 0.0},
			{"account": "Tax", "debit_in_account_currency": 0.0, "credit_in_account_currency": 30.0},
			{"account": "Payable", "debit_in_account_currency": 0.0, "credit_in_account_currency": 270.0},
		]
		amounts = {
			"Pay": {"E1": 100.0, "E2": 200.0},
			# Does not add up to the row, so the row is sent as it is
			"Tax": {"E1": -10.0},
			"Payable": {"E1": -90.0, "E2": -180.0},
		}

		split = journal_sync.split_by_employee(rows, amounts)

		self.assertEqual(
			[
				(r["account"], r.get("party"), r["debit_in_account_currency"], r["credit_in_account_currency"])
				for r in split
			],
			[
				("Pay", "E1", 100.0, 0),
				("Pay", "E2", 200.0, 0),
				("Tax", None, 0.0, 30.0),
				("Payable", "E1", 0, 90.0),
				("Payable", "E2", 0, 180.0),
			],
		)
		self.assertEqual(journal_sync.split_by_employee(rows, {}), rows)

	def test_journal_of_another_part_of_the_run_is_not_a_duplicate(self):
		doc = frappe._dict(name="_T-JV-2")
		remote = [{"name": "REMOTE-JV-1"}]
		for sent_for_others, expected in ((["REMOTE-JV-1"], None), ([], remote[0])):
			with (
				patch.object(journal_sync, "send_request", return_value=remote),
				patch.object(journal_sync.frappe, "get_all", return_value=sent_for_others),
			):
				found = journal_sync.find_target_journal_entry(doc, self.target, "", {}, "REMOTE-1", "Accrual")
			self.assertEqual(found, expected)

	def test_draft_payroll_journal_is_sent_when_it_is_made(self):
		payroll_row = {"reference_type": "Payroll Entry", "reference_name": "_T-PRUN-1"}
		accrual = frappe.get_doc(
			{"doctype": "Journal Entry", "voucher_type": "Journal Entry", "accounts": [payroll_row]}
		)
		other = frappe.get_doc({"doctype": "Journal Entry", "voucher_type": "Journal Entry", "accounts": [{}]})
		hook = "centhr.api.post.journal_entry.enqueue_journal_entry_sync"
		self.assertIn(hook, frappe.get_hooks("doc_events")["Journal Entry"]["after_insert"])
		with (
			patch.object(journal_sync, "get_targets", return_value=[self.target]),
			patch.object(journal_sync.frappe, "enqueue") as enqueue,
		):
			journal_sync.enqueue_journal_entry_sync(other)
			enqueue.assert_not_called()
			journal_sync.enqueue_journal_entry_sync(accrual)
			enqueue.assert_called_once()

	def test_lost_reason_names_the_check(self):
		message = self.get_message(post_sync, make_page("", ("validate_slips", "throw", "errprint")))
		self.assertIn("in its check validate_slips", message)
		self.assertIn("reason was lost", message)

	def test_plain_broken_pipe_keeps_its_message(self):
		message = self.get_message(post_sync, make_page(make_traceback(BROKEN_PIPE), ("errprint",)))
		self.assertIn("(broken pipe)", message)

	def test_entries_of_two_accounts_are_kept_apart(self):
		first, second = make_entry("_T-PRUN-1", "Payable A"), make_entry("_T-PRUN-2", "Payable B")
		self.create(first)
		self.create(second)
		self.create(second)
		self.assertEqual(self.site.writes, ["POST", "POST"])

		second.docstatus = 2
		self.update(second)
		self.assertEqual([entry["docstatus"] for entry in self.site.entries], [1, 2])

	def test_update_with_old_key_finds_its_own_entry(self):
		first, second = make_entry("_T-PRUN-1", "Payable A"), make_entry("_T-PRUN-2", "Payable B")
		self.create(first)
		self.create(second)
		second.docstatus = 2
		self.update(second, {fieldname: second.get(fieldname) for fieldname in OLD_KEY_FIELDS})
		self.assertEqual([entry["docstatus"] for entry in self.site.entries], [1, 2])

	def test_delete_removes_only_its_own_entry(self):
		first, second = make_entry("_T-PRUN-1", "Payable A"), make_entry("_T-PRUN-2", "Payable B")
		self.create(first)
		self.create(second)
		snapshot = {fieldname: second.get(fieldname) for fieldname in delete_sync.KEY_FIELDS}
		delete_sync.delete_payroll_entry({**snapshot, "name": second.name, "docstatus": 2})
		self.assertEqual([e["payroll_payable_account"] for e in self.site.entries], ["Payable A"])

	def test_delete_with_old_snapshot_still_works(self):
		doc = make_entry("_T-PRUN-1", "Payable A")
		self.create(doc)
		snapshot = {fieldname: doc.get(fieldname) for fieldname in OLD_KEY_FIELDS}
		delete_sync.delete_payroll_entry({**snapshot, "name": doc.name, "docstatus": 2})
		self.assertEqual(self.site.entries, [])

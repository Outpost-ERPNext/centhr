# Copyright (c) 2026, Outpost Work LLP and contributors
# For license information, please see license.txt

import html
import json
import re
from urllib.parse import quote

import frappe
import requests
from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import get_accounting_dimensions
from frappe import _
from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification
from frappe.utils import flt
from requests.adapters import HTTPAdapter, Retry

from centhr.api.payroll_run import get_entry_department

JOURNAL_ENTRY_ENDPOINT = "/api/resource/" + quote("Journal Entry")
PAYROLL_ENTRY_ENDPOINT = "/api/resource/" + quote("Payroll Entry")
EMPLOYEE_ENDPOINT = "/api/resource/Employee"
DEPARTMENT_ENDPOINT = "/api/resource/Department"
COMPANY_ENDPOINT = "/api/resource/Company/"
REQUEST_TIMEOUT = (10, 30)
MAX_RETRIES = 2
RESPONSE_LOG_LIMIT = 10000
MIGRATE_MODULE_PREFIX = "centhr.api.migrate."
FIELDS = (
	"voucher_type",
	"company",
	"posting_date",
	"title",
	"user_remark",
	"multi_currency",
	"party_not_required",
)
ACCOUNT_FIELDS = (
	"account",
	"party_type",
	"party",
	"debit_in_account_currency",
	"credit_in_account_currency",
	"exchange_rate",
	"cost_center",
	"project",
	"reference_type",
	"reference_name",
	"is_advance",
)
# A payroll run makes one entry per payable account, currency and department, so these and the department
# find it on the target
PAYROLL_KEY_FIELDS = (
	"company",
	"payroll_frequency",
	"start_date",
	"end_date",
	"posting_date",
	"payroll_payable_account",
	"currency",
)
# Account and Cost Center names are made from this field, the number and the company abbreviation
TREE_NAME_FIELDS = {"Account": "account_name", "Cost Center": "cost_center_name"}


class CentHRSyncError(frappe.ValidationError):
	pass


def enqueue_journal_entry_sync(doc, method=None):
	# Only the accrual entries HRMS books when a Payroll Entry's salary slips are submitted. They are sent as
	# soon as they are saved as drafts; submitting one here sends it only if that failed
	if frappe.flags.centhr_migration or not is_payroll_accrual(doc) or not get_targets(doc.company):
		return

	frappe.enqueue(
		"centhr.api.post.journal_entry.sync_journal_entry",
		queue="short",
		job_id=f"centhr_journal_entry_sync::{doc.name}",
		deduplicate=True,
		enqueue_after_commit=True,
		journal_entry=doc.name,
	)


def is_payroll_accrual(doc) -> bool:
	return doc.voucher_type == "Journal Entry" and bool(get_payroll_entry(doc))


def get_payroll_entry(doc) -> str | None:
	for row in doc.accounts:
		if row.reference_type == "Payroll Entry" and row.reference_name:
			return row.reference_name
	return None


def sync_journal_entry(journal_entry: str) -> None:
	# The job or a resync can run after the entry was deleted or cancelled
	if not frappe.db.exists("Journal Entry", {"name": journal_entry, "docstatus": ["!=", 2]}):
		return
	doc = frappe.get_doc("Journal Entry", journal_entry)

	payload = build_payload(doc)
	failed_targets = []

	for target in get_targets(doc.company):
		try:
			sync_to_target(doc, payload, target)
		except CentHRSyncError:
			failed_targets.append(target.base_url)
		except Exception as e:
			insert_log(doc, target, status="Failed", error=f"{type(e).__name__}: {e}")
			failed_targets.append(target.base_url)

	if failed_targets:
		notify_failure(doc, failed_targets)


def get_targets(company: str) -> list:
	settings = frappe.get_cached_doc("CentHr Settings")
	return [row for row in settings.authorization if row.company == company]


def build_payload(doc) -> dict:
	row_fields = ACCOUNT_FIELDS + tuple(get_accounting_dimensions())
	payload = {fieldname: doc.get(fieldname) for fieldname in FIELDS}
	payload["accounts"] = [
		{fieldname: row.get(fieldname) for fieldname in row_fields if row.get(fieldname) not in (None, "")}
		for row in doc.accounts
	]
	payload["accounts"] = split_by_employee(payload["accounts"], get_employee_amounts(doc))
	# Made as a draft on the target, for review there before it is submitted
	payload["docstatus"] = 0
	return frappe.parse_json(frappe.as_json(payload))


def get_employee_amounts(doc) -> dict[str, dict[str, float]]:
	"""Account -> employee -> debit less credit, from the salary slips the journal entry books."""
	slips = frappe.get_all(
		"Salary Slip", filters={"journal_entry": doc.name, "docstatus": 1}, fields=["name", "employee", "net_pay"]
	)
	if not slips:
		return {}

	employee_of = {slip.name: slip.employee for slip in slips}
	details = frappe.get_all(
		"Salary Detail",
		filters={
			"parenttype": "Salary Slip",
			"parent": ["in", list(employee_of)],
			"parentfield": ["in", ["earnings", "deductions"]],
		},
		fields=["parent", "parentfield", "salary_component", "amount"],
	)
	account_of = dict(
		frappe.get_all(
			"Salary Component Account",
			filters={"company": doc.company, "parent": ["in", [row.salary_component for row in details] or [""]]},
			fields=["parent", "account"],
			as_list=True,
		)
	)
	payable = frappe.db.get_value("Payroll Entry", get_payroll_entry(doc), "payroll_payable_account")

	amounts = {}
	for row in details:
		amount = row.amount if row.parentfield == "earnings" else -row.amount
		add_amount(amounts, account_of.get(row.salary_component), employee_of[row.parent], amount)
	for slip in slips:
		add_amount(amounts, payable, slip.employee, -slip.net_pay)
	return amounts


def add_amount(amounts: dict, account: str | None, employee: str, amount: float) -> None:
	by_employee = amounts.setdefault(account, {})
	by_employee[employee] = flt(by_employee.get(employee, 0) + amount, 2)


def split_by_employee(rows: list[dict], amounts: dict[str, dict[str, float]]) -> list[dict]:
	"""One row per employee, as the target requires a party on its payroll accounts. A row whose employees do
	not add up to it, such as one split over cost centers, stays as it is."""
	split = []
	for row in rows:
		total = flt(row.get("debit_in_account_currency")) - flt(row.get("credit_in_account_currency"))
		by_employee = {employee: amount for employee, amount in amounts.get(row["account"], {}).items() if amount}
		if row.get("party") or not by_employee or flt(sum(by_employee.values()) - total, 2):
			split.append(row)
			continue
		split += [
			{
				**row,
				"party_type": "Employee",
				"party": employee,
				"debit_in_account_currency": max(amount, 0),
				"credit_in_account_currency": max(-amount, 0),
			}
			for employee, amount in by_employee.items()
		]
	return split


def sync_to_target(doc, payload: dict, target) -> None:
	base_url = target.base_url.rstrip("/")
	headers = {
		"Authorization": f"token {target.api_key}:{target.get_password('api_secret')}",
		"Accept": "application/json",
	}
	url = base_url + JOURNAL_ENTRY_ENDPOINT

	payroll_entry = get_payroll_entry(doc)
	target_payroll_entry = find_target_payroll_entry(doc, target, base_url, headers, payroll_entry)
	if find_target_journal_entry(doc, target, url, headers, target_payroll_entry, payload["user_remark"]):
		insert_log(
			doc,
			target,
			status="Success",
			error=_("Journal Entry for Payroll Entry {0} already exists in the target system").format(
				payroll_entry
			),
		)
		return

	payload = map_links(doc, target, base_url, headers, payload, target_payroll_entry)
	send_request(doc, target, "POST", url, headers, json=payload)


def find_target_payroll_entry(doc, target, base_url: str, headers: dict, payroll_entry: str) -> str:
	entry = frappe.get_doc("Payroll Entry", payroll_entry)
	department = get_entry_department(entry)
	target_department = find_target_department(doc, target, base_url, headers, department)
	if target_department is None:
		fail(doc, target, _("Department {0} does not exist in the target system").format(department))
	data = send_request(
		doc,
		target,
		"GET",
		base_url + PAYROLL_ENTRY_ENDPOINT,
		headers,
		params={
			"filters": json.dumps(
				[[fieldname, "=", str(entry.get(fieldname))] for fieldname in PAYROLL_KEY_FIELDS]
				+ [
					["department", "=", target_department]
					if target_department
					else ["department", "is", "not set"],
					["docstatus", "!=", 2],
				]
			),
			"fields": json.dumps(["name"]),
			"limit_page_length": 1,
		},
	)
	if not data:
		fail(doc, target, _("Payroll Entry {0} is not synced to the target system").format(payroll_entry))
	return data[0]["name"]


def find_target_department(doc, target, base_url: str, headers: dict, department: str | None) -> str | None:
	"""The target's name of the department, None when it does not have it."""
	if not department:
		return ""

	values = frappe.db.get_value("Department", department, ["department_name", "company"], as_dict=True)
	# A department without a company, like "All Departments", has the same name everywhere
	if not values or not values.company:
		return department

	# The target can keep a short code as the department_name, such as ACT for Accounts, under the same ID
	for fieldname, value in (("name", department), ("department_name", values.department_name)):
		data = send_request(
			doc,
			target,
			"GET",
			base_url + DEPARTMENT_ENDPOINT,
			headers,
			params={
				"filters": json.dumps([[fieldname, "=", value], ["company", "=", values.company]]),
				"fields": json.dumps(["name"]),
				"limit_page_length": 1,
			},
		)
		if data:
			return data[0]["name"]
	return None


def find_target_journal_entry(
	doc, target, url: str, headers: dict, target_payroll_entry: str, user_remark: str | None
) -> dict | None:
	# The user remark tells the salary accrual from the employer contribution accrual of the same run
	data = send_request(
		doc,
		target,
		"GET",
		url,
		headers,
		params={
			"filters": json.dumps(
				[
					["Journal Entry Account", "reference_type", "=", "Payroll Entry"],
					["Journal Entry Account", "reference_name", "=", target_payroll_entry],
					["user_remark", "=", user_remark or ""],
					["docstatus", "!=", 2],
				]
			),
			"fields": json.dumps(["name"]),
			"limit_page_length": 0,
		},
	)
	# Slips of a run submitted in parts have an entry each, with the same remark
	of_others = get_names_sent_for_others(doc, url, [row["name"] for row in data])
	return next((row for row in data if row["name"] not in of_others), None)


def get_names_sent_for_others(doc, url: str, target_names: list[str]) -> set[str]:
	"""Those of the target's journal entries that were made for another journal entry than this one."""
	if not target_names:
		return set()
	return set(
		frappe.get_all(
			"CentHR API Logger",
			filters={
				"doctypes": "Journal Entry",
				"endpoint": url,
				"request_method": "POST",
				"status": "Success",
				"target_reference": ["in", target_names],
				"reference_name": ["!=", doc.name],
			},
			pluck="target_reference",
		)
	)


def map_links(doc, target, base_url: str, headers: dict, payload: dict, target_payroll_entry: str) -> dict:
	tree_names = TreeNames(doc, target, base_url, headers)
	parties = [row["party"] for row in payload["accounts"] if row.get("party_type") == "Employee"]
	employees = get_target_employees(doc, target, base_url, headers, parties)

	accounts = []
	for row in payload["accounts"]:
		row = {**row, "account": tree_names.get("Account", row["account"])}
		if row.get("cost_center"):
			row["cost_center"] = tree_names.get("Cost Center", row["cost_center"])
		if row.get("party_type") == "Employee" and row.get("party"):
			row["party"] = employees[row["party"]]
		if row.get("reference_type") == "Payroll Entry":
			row["reference_name"] = target_payroll_entry
		elif row.get("reference_type") == "Employee Advance":
			row["reference_name"] = get_synced_name(doc, target, "Employee Advance", row["reference_name"])
		accounts.append(row)

	title = payload.get("title")
	# The salary accrual is titled with its payroll payable account
	if title and frappe.db.exists("Account", title):
		title = tree_names.get("Account", title)

	return {**payload, "title": title, "accounts": accounts}


def get_target_employees(doc, target, base_url: str, headers: dict, employees: list[str]) -> dict[str, str]:
	if not employees:
		return {}

	employee_numbers = {
		name: employee_number or name
		for name, employee_number in frappe.get_all(
			"Employee",
			filters={"name": ("in", list(set(employees)))},
			fields=["name", "employee_number"],
			as_list=True,
		)
	}
	data = send_request(
		doc,
		target,
		"GET",
		base_url + EMPLOYEE_ENDPOINT,
		headers,
		params={
			# Employees migrated from the target keep its ID there and may have no employee_number
			"or_filters": json.dumps(
				[
					["employee_number", "in", sorted(set(employee_numbers.values()))],
					["name", "in", sorted(set(employee_numbers.values()))],
				]
			),
			"fields": json.dumps(["name", "employee_number"]),
			"limit_page_length": 0,
		},
	)
	target_employees = {row["name"]: row["name"] for row in data if not row.get("employee_number")}
	target_employees.update(
		{row["employee_number"]: row["name"] for row in data if row.get("employee_number")}
	)

	missing = sorted({employee_numbers.get(e, e) for e in employees} - set(target_employees))
	if missing:
		fail(doc, target, _("Employee {0} is not synced to the target system").format(", ".join(missing)))

	return {e: target_employees[employee_numbers.get(e, e)] for e in employees}


class TreeNames:
	"""Local Account / Cost Center name → target name. The target can have another company abbreviation,
	so a record is matched by name, then by the name with the target's abbreviation, then by
	account_name or cost_center_name within the company."""

	def __init__(self, doc, target, base_url: str, headers: dict):
		self.doc = doc
		self.target = target
		self.base_url = base_url
		self.headers = headers
		self.cache = {}
		self._target_abbr = None

	def get(self, doctype: str, name: str) -> str:
		key = (doctype, name)
		if key not in self.cache:
			self.cache[key] = self.find(doctype, name)
		return self.cache[key]

	def find(self, doctype: str, name: str) -> str:
		candidates = [name]
		local_abbr = frappe.get_cached_value("Company", self.target.company, "abbr")
		suffix = f" - {local_abbr}"
		if self.target_abbr and self.target_abbr != local_abbr and name.endswith(suffix):
			candidates.append(f"{name.removesuffix(suffix)} - {self.target_abbr}")

		found = {row["name"] for row in self.get_list(doctype, [["name", "in", candidates]])}
		for candidate in candidates:
			if candidate in found:
				return candidate

		name_field = TREE_NAME_FIELDS[doctype]
		title = frappe.db.get_value(doctype, name, name_field)
		if title:
			data = self.get_list(doctype, [[name_field, "=", title], ["company", "=", self.target.company]])
			if data:
				return data[0]["name"]

		fail(self.doc, self.target, _("{0} {1} does not exist in the target system").format(_(doctype), name))

	def get_list(self, doctype: str, filters: list) -> list:
		return send_request(
			self.doc,
			self.target,
			"GET",
			f"{self.base_url}/api/resource/{quote(doctype)}",
			self.headers,
			params={"filters": json.dumps(filters), "fields": json.dumps(["name"]), "limit_page_length": 0},
		)

	@property
	def target_abbr(self) -> str | None:
		if self._target_abbr is None:
			data = send_request(
				self.doc,
				self.target,
				"GET",
				self.base_url + COMPANY_ENDPOINT + quote(self.target.company, safe=""),
				self.headers,
			)
			self._target_abbr = (data or {}).get("abbr") or ""
		return self._target_abbr


def get_synced_name(doc, target, doctype: str, name: str) -> str:
	# Pushed from here: the POST log holds the target name. Migrated from the target: the migration
	# tool logs the target name as reference_name and the local name as target_reference.
	pushed = frappe.db.get_value(
		"CentHR API Logger",
		{
			"doctypes": doctype,
			"reference_name": name,
			"endpoint": f"{target.base_url.rstrip('/')}/api/resource/{quote(doctype)}",
			"request_method": "POST",
			"status": "Success",
			"target_reference": ("is", "set"),
		},
		"target_reference",
		order_by="creation desc",
	)
	synced = pushed or frappe.db.get_value(
		"CentHR API Logger",
		{
			"doctypes": doctype,
			"target_reference": name,
			"company": target.company,
			"sync_method": ("like", f"{MIGRATE_MODULE_PREFIX}%"),
			"status": "Success",
		},
		"reference_name",
		order_by="creation desc",
	)
	if not synced:
		fail(doc, target, _("{0} {1} is not synced to the target system").format(_(doctype), name))
	return synced


def fail(doc, target, error: str) -> None:
	insert_log(doc, target, status="Failed", error=error)
	frappe.throw(error, exc=CentHRSyncError, title=_("CentHR Sync Failed"))


def send_request(doc, target, method: str, url: str, headers: dict, **kwargs) -> dict | list:
	log_fields = {"request_method": method, "endpoint": url, "request_payload": kwargs.get("json")}
	response = None

	try:
		response = get_session().request(method, url, headers=headers, timeout=REQUEST_TIMEOUT, **kwargs)
		data, error = parse_response(response, method)
	except requests.Timeout:
		data, error = None, _("Request timed out after {0} seconds").format(sum(REQUEST_TIMEOUT))
	except requests.ConnectionError:
		data, error = None, _("Could not connect to the target system")
	except requests.RequestException as e:
		data, error = None, f"{type(e).__name__}: {e}"

	if response is not None:
		log_fields.update(http_status=response.status_code, api_response=response.text[:RESPONSE_LOG_LIMIT])

	if method == "POST" and response is not None and response.status_code == 409:
		insert_log(
			doc,
			target,
			status="Success",
			error=_("Journal Entry already exists in the target system"),
			**log_fields,
		)
		return {}

	if error:
		insert_log(doc, target, status="Failed", error=error, **log_fields)
		frappe.throw(error, exc=CentHRSyncError, title=_("CentHR Sync Failed"))

	if isinstance(data, dict):
		log_fields["target_reference"] = data.get("name")
	elif data:
		log_fields["target_reference"] = data[0].get("name")

	insert_log(doc, target, status="Success", **log_fields)
	return data


def get_session() -> requests.Session:
	# Retry connection errors only; a 500 from the target is returned so its error page gets logged
	session = requests.Session()
	session.mount("http://", HTTPAdapter(max_retries=Retry(total=MAX_RETRIES, raise_on_status=False)))
	session.mount("https://", HTTPAdapter(max_retries=Retry(total=MAX_RETRIES, raise_on_status=False)))
	return session


def parse_response(response, method: str) -> tuple[dict | list | None, str | None]:
	if not response.ok:
		return None, get_http_error(response)

	try:
		data = response.json()["data"]
	except ValueError, KeyError, TypeError:
		return None, _("Malformed response from the target system")

	return data, None


def get_http_error(response) -> str:
	status = response.status_code
	if status in (401, 403):
		return _(
			"HTTP {0}: authentication failed. Check the API Key and API Secret in CentHr Settings"
		).format(status)
	if status == 404:
		return _("HTTP 404: endpoint not found. Check the Base URL in CentHr Settings")
	if status in (400, 417, 422):
		return _("HTTP {0}: the target rejected the Journal Entry data. {1}").format(
			status, get_target_message(response)
		)
	if status >= 500:
		return _("HTTP {0}: target server error. {1}").format(status, get_target_message(response))
	return _("HTTP {0}: unexpected response").format(status)


def get_target_message(response) -> str:
	try:
		body = response.json()
	except ValueError:
		return get_html_error(response.text)

	if not isinstance(body, dict):
		return ""
	return body.get("exception") or body.get("exc_type") or ""


def get_html_error(text: str) -> str:
	# Werkzeug debugger page: keep the title plus every traceback frame, as the page itself is truncated in the log
	title = re.search(r"<title>(.*?)</title>", text, re.DOTALL)
	frames = re.findall(
		r'<cite class="filename">"(.*?)"</cite>,\s*line <em class="line">(\d+)</em>,\s*'
		r'in <code class="function">(.*?)</code>.*?<pre class="line current">(.*?)</pre>',
		text,
		re.DOTALL,
	)
	if not title and not frames:
		return text[:500]

	lines = [title.group(1).strip() if title else ""]
	if "BrokenPipeError" in lines[0] and (hidden_error := get_hidden_error(text)):
		lines.append(f"Caused by: {hidden_error}")
	for filename, lineno, function, code in frames:
		code = html.unescape(re.sub(r"<[^>]+>", "", code)).strip()
		lines.append(f"{filename}:{lineno} in {function}: {code}")
	return "\n".join(lines)


def get_hidden_error(text: str) -> str | None:
	"""The error the target was reporting when its console broke, from the page's plain text traceback."""
	traceback = re.search(r'<textarea[^>]*name="code"[^>]*>(.*?)</textarea>', text, re.DOTALL)
	if not traceback:
		return None

	before, divider, _after = html.unescape(traceback.group(1)).rpartition(
		"During handling of the above exception"
	)
	if not divider:
		return None

	# The lines of a traceback are indented; the exception that ends it is not
	last_traceback = before.rpartition("Traceback (most recent call last):")[2]
	exception = re.search(r"^[\w.]+(?:: .*)?$", last_traceback, re.DOTALL | re.MULTILINE)
	if not exception:
		return None
	message = re.sub(r"<br\s*/?>", " ", exception.group())
	return " ".join(re.sub(r"<[^>]+>", "", message).split())


def insert_log(doc, target, status: str, error: str | None = None, **fields) -> None:
	if isinstance(fields.get("request_payload"), dict):
		fields["request_payload"] = frappe.as_json(fields["request_payload"])

	frappe.get_doc(
		{
			"doctype": "CentHR API Logger",
			"doctypes": "Journal Entry",
			"reference_name": doc.name,
			"name1": doc.get("title") or doc.name,
			"company": target.company,
			"status": status,
			"error": error,
			**fields,
		}
	).insert(ignore_permissions=True)


def notify_failure(doc, failed_targets: list[str]) -> None:
	users = [row.user for row in frappe.get_cached_doc("CentHr Settings").error_alerts]
	if not users:
		return

	enqueue_create_notification(
		users,
		{
			"type": "Alert",
			"document_type": "Journal Entry",
			"document_name": doc.name,
			"subject": _("CentHR sync of Journal Entry {0} failed for: {1}").format(
				doc.name, ", ".join(failed_targets)
			),
		},
	)

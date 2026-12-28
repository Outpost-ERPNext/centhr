# Copyright (c) 2026, Outpost Work LLP and contributors
# For license information, please see license.txt

import html
import json
import re
from urllib.parse import quote, unquote

import frappe
import requests
from frappe import _
from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification
from requests.adapters import HTTPAdapter, Retry

from centhr.api.payroll_run import get_entry_department

PAYROLL_ENTRY_ENDPOINT = "/api/resource/" + quote("Payroll Entry")
DEPARTMENT_ENDPOINT = "/api/resource/Department"
REQUEST_TIMEOUT = (10, 30)
MAX_RETRIES = 2
RESPONSE_LOG_LIMIT = 10000
# A payroll run makes one entry per payable account, currency and department, so these find it on the target
KEY_FIELDS = (
	"company",
	"payroll_frequency",
	"start_date",
	"end_date",
	"posting_date",
	"payroll_payable_account",
	"currency",
	"department",
)


class CentHRSyncError(frappe.ValidationError):
	pass


def enqueue_payroll_entry_delete(doc, method=None):
	if not get_targets(doc.company):
		return

	frappe.enqueue(
		"centhr.api.delete.payroll_entry.delete_payroll_entry",
		queue="short",
		job_id=f"centhr_payroll_entry_delete::{doc.name}",
		deduplicate=True,
		enqueue_after_commit=True,
		payroll_entry={
			**frappe.parse_json(frappe.as_json({fieldname: doc.get(fieldname) for fieldname in KEY_FIELDS})),
			"department": get_entry_department(doc),
			"name": doc.name,
			"docstatus": doc.docstatus,
		},
	)


def delete_payroll_entry(payroll_entry: dict) -> None:
	doc = frappe._dict(payroll_entry)
	failed_targets = []

	for target in get_targets(doc.company):
		try:
			sync_to_target(doc, target)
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


def sync_to_target(doc, target) -> None:
	base_url = target.base_url.rstrip("/")
	url = base_url + PAYROLL_ENTRY_ENDPOINT
	headers = {
		"Authorization": f"token {target.api_key}:{target.get_password('api_secret')}",
		"Accept": "application/json",
	}

	key = get_key(doc)
	if "department" in key:
		key["department"] = find_target_department(doc, target, base_url, headers, key["department"])
	# A department the target does not have cannot have a payroll entry there
	target_payroll_entry = (
		find_target_payroll_entry(doc, target, url, headers, key, get_target_docstatus(doc))
		if key.get("department", "") is not None
		else None
	)
	if not target_payroll_entry:
		insert_log(
			doc,
			target,
			status="Success",
			error=_("No matching Payroll Entry for {0} from {1} to {2} in the target system").format(
				doc.company, doc.start_date, doc.end_date
			),
		)
		return

	target_url = f"{url}/{quote(target_payroll_entry['name'], safe='')}"
	if target_payroll_entry["docstatus"] == 1:
		# The local cancel did not reach the target; its own cancel removes the Salary Slips first
		send_request(doc, target, "PUT", target_url, headers, json={"docstatus": 2})

	send_request(doc, target, "DELETE", target_url, headers)


def get_target_docstatus(doc) -> list[int]:
	if doc.docstatus == 0:
		return [0]
	# A submitted record on the target with the same key belongs to the local amendment, if there is one
	if has_local_amendment(doc):
		return [2]
	return [1, 2]


def get_key(doc) -> dict:
	# Jobs and logs saved before a field became part of the key do not have it
	return {fieldname: doc[fieldname] for fieldname in KEY_FIELDS if fieldname in doc}


def has_local_amendment(doc) -> bool:
	key = get_key(doc)
	department = key.pop("department", None)
	names = frappe.get_all(
		"Payroll Entry", filters={**key, "docstatus": ("!=", 2), "name": ("!=", doc.name)}, pluck="name"
	)
	return any(
		department is None or get_entry_department(frappe.get_doc("Payroll Entry", name)) == department
		for name in names
	)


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


def get_key_filters(key: dict) -> list:
	# Without a department it must not match the entry of another department
	return [
		[fieldname, "=", key[fieldname]] if key[fieldname] else [fieldname, "is", "not set"]
		for fieldname in KEY_FIELDS
		if fieldname in key
	]


def find_target_payroll_entry(
	doc, target, url: str, headers: dict, key: dict, docstatus: list[int]
) -> dict | None:
	# A submitted record comes before a cancelled one
	data = send_request(
		doc,
		target,
		"GET",
		url,
		headers,
		params={
			"filters": json.dumps(
				get_key_filters(key) + [["docstatus", "in", docstatus]]
			),
			"fields": json.dumps(["name", "docstatus"]),
			"order_by": "docstatus asc",
			"limit_page_length": 1,
		},
	)
	return data[0] if data else None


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

	if error:
		insert_log(doc, target, status="Failed", error=error, **log_fields)
		frappe.throw(error, exc=CentHRSyncError, title=_("CentHR Delete Failed"))

	if method == "DELETE":
		log_fields["target_reference"] = unquote(url.rsplit("/", 1)[-1])
	elif isinstance(data, dict):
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

	if method == "DELETE":
		# older Frappe versions reply with {"message": "ok"} instead of {"data": ...}
		return None, None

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
		return _("HTTP {0}: the target refused to delete the Payroll Entry. {1}").format(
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
			"doctypes": "Payroll Entry",
			"reference_name": doc.name,
			"name1": doc.get("employee_name") or doc.name,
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
			"subject": _("CentHR delete of Payroll Entry {0} failed for: {1}").format(
				doc.name, ", ".join(failed_targets)
			),
		},
	)

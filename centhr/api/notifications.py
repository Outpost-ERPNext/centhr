"""Notifications for the CentHR frontend.

Tells requesters when a workflow moves their document (approved, rejected, ...), and lists the
session user's Notification Log entries and the approvals waiting for them.
"""

import re

import frappe
from frappe import _
from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification
from frappe.model.workflow import apply_workflow, get_transitions, get_workflow_name, get_workflow_state_field
from frappe.utils import strip_html

# Approved and rejected in the IOU module go through centhr.api.iou.apply_iou_action (SOP routing)
IOU_DOCTYPES = {"Employee Advance", "Expense Claim"}
IOU_LINK = "/iou/dashboard"
PENDING_LIMIT = 50
SKIP_USERS = {"Guest", "Administrator"}

POSITIVE = re.compile(r"approv|accept", re.I)
NEGATIVE = re.compile(r"reject|declin|cancel", re.I)


def notify_workflow_change(doc, method=None):
	"""doc_events["*"]["on_change"]: notify the requester when the workflow state changes."""
	workflow = get_workflow_name(doc.doctype)
	if not workflow:
		return
	state_field = get_workflow_state_field(workflow)
	if not state_field or not doc.has_value_changed(state_field) or not doc.get_doc_before_save():
		return

	users = requester_users(doc) - SKIP_USERS - {frappe.session.user}
	if not users:
		return

	state = doc.get(state_field)
	enqueue_create_notification(
		list(users),
		{
			"type": "Alert",
			"document_type": doc.doctype,
			"document_name": doc.name,
			"from_user": frappe.session.user,
			"subject": _("{0} {1} is now {2} by {3}").format(
				_(doc.doctype), doc.name, _(state), frappe.utils.get_fullname(frappe.session.user)
			),
		},
	)


def requester_users(doc) -> set[str]:
	users = {doc.owner}
	if doc.meta.has_field("employee") and doc.get("employee"):
		user_id = frappe.db.get_value("Employee", doc.employee, "user_id")
		if user_id:
			users.add(user_id)
	return {u for u in users if u}


@frappe.whitelist()
def get_notifications(
	doctype: str | None = None, unread_only: int = 0, start: int = 0, limit: int = 20
) -> dict:
	"""The session user's Notification Log entries, newest first."""
	filters = notification_filters(doctype, unread_only)
	rows = frappe.get_list(
		"Notification Log",
		filters=filters,
		fields=["name", "type", "subject", "document_type", "document_name", "from_user", "read", "creation", "link"],
		order_by="creation desc",
		start=int(start),
		limit=int(limit),
	)
	for row in rows:
		row.subject = strip_html(row.subject or "")
		row.outcome = outcome_of(row.subject)
		row.from_user_name = frappe.utils.get_fullname(row.from_user) if row.from_user else None
	return {"rows": rows, "total": frappe.db.count("Notification Log", filters)}


@frappe.whitelist()
def get_notification_doctypes() -> list[str]:
	"""DocTypes that the session user has notifications or pending approvals for, for the filter."""
	logged = frappe.get_all(
		"Notification Log",
		filters={"for_user": frappe.session.user, "document_type": ["is", "set"]},
		pluck="document_type",
		distinct=True,
	)
	pending = {row.reference_doctype for row in open_workflow_actions()}
	return sorted(set(logged) | pending)


@frappe.whitelist()
def get_pending_approvals(doctype: str | None = None) -> list[dict]:
	"""Open Workflow Actions for the session user, with the actions they may take now."""
	result = []
	for action in open_workflow_actions(doctype):
		if not frappe.has_permission(action.reference_doctype, "read", action.reference_name):
			continue
		doc = frappe.get_doc(action.reference_doctype, action.reference_name)
		is_iou = action.reference_doctype in IOU_DOCTYPES
		result.append(
			{
				"name": action.name,
				"doctype": action.reference_doctype,
				"docname": action.reference_name,
				"workflow_state": action.workflow_state,
				"title": doc.get("employee_name") or doc.get_title(),
				"creation": action.creation,
				"transitions": [] if is_iou else [t.action for t in transitions_for(doc)],
				"link": IOU_LINK if is_iou else None,
			}
		)
	return result


@frappe.whitelist(methods=["POST"])
def apply_pending_action(doctype: str, name: str, action: str) -> dict:
	"""Apply a workflow action from the Notifications page. apply_workflow checks it is allowed."""
	if doctype in IOU_DOCTYPES:
		frappe.throw(_("Approve or reject {0} from the IOU dashboard").format(_(doctype)))
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")
	updated = apply_workflow(doc.as_dict(), action)
	state_field = get_workflow_state_field(get_workflow_name(doctype))
	return {"doctype": doctype, "name": name, "workflow_state": updated.get(state_field)}


@frappe.whitelist()
def get_notification_summary() -> dict:
	"""Counts for the sidebar badge."""
	return {
		"unread": frappe.db.count("Notification Log", {"for_user": frappe.session.user, "read": 0}),
		"pending": len(open_workflow_actions()),
	}


def open_workflow_actions(doctype: str | None = None):
	filters = {"status": "Open"}
	if doctype:
		filters["reference_doctype"] = doctype
	# Workflow Action's permission query keeps this to the user's own actions and roles
	return frappe.get_list(
		"Workflow Action",
		filters=filters,
		fields=["name", "reference_doctype", "reference_name", "workflow_state", "creation"],
		order_by="creation desc",
		limit=PENDING_LIMIT,
	)


def transitions_for(doc) -> list:
	try:
		return get_transitions(doc)
	except frappe.ValidationError:
		return []


def notification_filters(doctype: str | None, unread_only) -> dict:
	filters = {"for_user": frappe.session.user}
	if doctype:
		filters["document_type"] = doctype
	if int(unread_only or 0):
		filters["read"] = 0
	return filters


def outcome_of(text: str) -> str | None:
	if NEGATIVE.search(text):
		return "rejected"
	if POSITIVE.search(text):
		return "approved"
	return None

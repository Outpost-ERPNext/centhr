"""Department Transfers are approved by the head of the current department, then by the head of the new one."""

from centhr.customization.workflow import create_workflow

DOCTYPE = "Department Transfer"
WORKFLOW = "Department Transfer Approval"

STATE_PENDING = "Pending"
STATE_CURRENT_HEAD = "Approved by Current HOD"
STATE_APPROVED = "Approved"
STATE_REJECTED = "Rejected"


def setup_department_transfer_approval():
	create_workflow(
		WORKFLOW,
		DOCTYPE,
		states=[
			{"state": STATE_PENDING, "doc_status": 0, "allow_edit": "HR User"},
			{"state": STATE_CURRENT_HEAD, "doc_status": 0, "allow_edit": "HR Manager"},
			# Before Rejected: Frappe gives submitted transfers from before the workflow the first submitted state
			{"state": STATE_APPROVED, "doc_status": 1, "allow_edit": "HR Manager"},
			{"state": STATE_REJECTED, "doc_status": 1, "allow_edit": "HR Manager"},
		],
		transitions=[
			*steps(STATE_PENDING, STATE_CURRENT_HEAD, "old_department_head"),
			*steps(STATE_CURRENT_HEAD, STATE_APPROVED, "new_department_head"),
		],
	)


def steps(state: str, next_state: str, head_field: str) -> list[dict]:
	"""The department head approves or rejects. HR steps in when the department has no head."""
	return [
		{"state": state, "action": action, "next_state": target, "allowed": allowed, "condition": condition}
		for action, target in (("Approve", next_state), ("Reject", STATE_REJECTED))
		for allowed, condition in (
			("All", f"doc.{head_field} == frappe.session.user"),
			("HR Manager", f"not doc.{head_field}"),
		)
	]

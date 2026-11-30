# Copyright (c) 2026, Outpost Work LLP and Contributors
# See license.txt

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from centhr.api.notifications import get_notifications, notify_workflow_change, outcome_of

REQUESTER = "_test_centhr_notify@example.com"
M = "centhr.api.notifications"


class TestNotifications(IntegrationTestCase):
	def setUp(self):
		if not frappe.db.exists("User", REQUESTER):
			frappe.get_doc({"doctype": "User", "email": REQUESTER, "first_name": "Notify"}).insert(
				ignore_permissions=True
			)
		frappe.db.delete("Notification Log", {"for_user": REQUESTER})

	def make_todo(self):
		todo = frappe.get_doc({"doctype": "ToDo", "description": "_Test notify", "status": "Open"}).insert()
		todo.db_set("owner", REQUESTER)
		todo.reload()
		return todo

	def logs(self):
		return frappe.get_all("Notification Log", filters={"for_user": REQUESTER}, pluck="subject")

	# ToDo stands in for a workflow DocType, with status as its workflow state
	@patch(f"{M}.get_workflow_state_field", return_value="status")
	@patch(f"{M}.get_workflow_name", return_value="_Test Workflow")
	def test_state_change_notifies_requester_not_actor(self, *_):
		todo = self.make_todo()
		todo.status = "Closed"
		todo.save()  # runs on_change through the "*" hook
		self.assertEqual(len(self.logs()), 1)
		self.assertIn("Closed", self.logs()[0])
		self.assertFalse(frappe.db.exists("Notification Log", {"for_user": "Administrator", "document_name": todo.name}))

	@patch(f"{M}.get_workflow_state_field", return_value="status")
	@patch(f"{M}.get_workflow_name", return_value="_Test Workflow")
	def test_save_without_state_change_is_quiet(self, *_):
		todo = self.make_todo()
		todo.description = "_Test notify edited"
		todo.save()
		self.assertEqual(self.logs(), [])

	@patch(f"{M}.get_workflow_name", return_value=None)
	def test_doctype_without_workflow_is_ignored(self, *_):
		todo = self.make_todo()
		todo.status = "Closed"
		notify_workflow_change(todo)
		self.assertEqual(self.logs(), [])

	def test_outcome(self):
		self.assertEqual(outcome_of("Leave Application X is now Approved by HR"), "approved")
		self.assertEqual(outcome_of("Leave Application X is now Rejected by HR"), "rejected")
		self.assertIsNone(outcome_of("CentHR update failed"))

	def test_get_notifications_lists_only_own(self):
		frappe.get_doc(
			{"doctype": "Notification Log", "for_user": REQUESTER, "type": "Alert", "subject": "<b>Approved</b>"}
		).insert(ignore_permissions=True)
		frappe.set_user(REQUESTER)
		try:
			res = get_notifications()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(res["total"], 1)
		self.assertEqual(res["rows"][0].subject, "Approved")
		self.assertEqual(res["rows"][0].outcome, "approved")

from unittest.mock import patch

import frappe

from centhr.api.payroll import generate_payroll, generate_payroll_batches
from centhr.api.payroll_run import PayrollGenerator
from centhr.payroll_dashboard import api, confidential, permissions, processing, settings
from centhr.payroll_dashboard.test_payroll import END, START, STRUCTURE, PayrollTestCase
from centhr.pms.testing import make_user


class TestSlipSubmitters(PayrollTestCase):
	"""The roles of CentHr Settings that may submit salary slips, wherever they are submitted."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.hr_user = make_user("payroll-submit-hr", ["HR Manager"])
		cls.accounts_user = make_user("payroll-submit-accounts", ["HR Manager", "Accounts Manager"])

	def setUp(self):
		# Cleanups run last first: back to Administrator, then the roles as they were
		self.addCleanup(permissions.save_submitter_roles, permissions.get_submitter_roles())
		self.addCleanup(frappe.set_user, "Administrator")
		permissions.save_submitter_roles([])

	def test_no_roles_leaves_it_to_the_salary_slip_permission(self):
		self.assertTrue(permissions.can_submit_slips(self.hr_user))
		self.assertEqual(settings.get_settings(self.company)["submitter_roles"], [])

	def test_only_the_listed_roles_submit(self):
		permissions.save_submitter_roles(["Accounts Manager", "Accounts Manager"])

		self.assertEqual(permissions.get_submitter_roles(), ["Accounts Manager"])
		self.assertFalse(permissions.can_submit_slips(self.hr_user))
		self.assertTrue(permissions.can_submit_slips(self.accounts_user))
		self.assertTrue(permissions.may_submit_by_role("Administrator"))

		entry = PayrollGenerator(self.company, START, END, "Regular").run()
		slips = frappe.get_all("Salary Slip", filters={"payroll_entry": entry}, pluck="name")
		frappe.set_user(self.hr_user)
		self.assertFalse(processing.get_processing(self.scope)["can_submit_slips"])
		# The dashboard refuses once, and the hook refuses Desk and the payroll run
		with self.assertRaises(frappe.PermissionError):
			processing.update_slips("submit", slips)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc("Salary Slip", slips[0]).submit()

		frappe.set_user(self.accounts_user)
		frappe.get_doc("Salary Slip", slips[0]).submit()
		self.assertEqual(frappe.db.get_value("Salary Slip", slips[0], "docstatus"), 1)

	def test_roles_are_saved_from_the_payroll_settings(self):
		saved = settings.save_settings(self.company, 1, False, submitter_roles=["Accounts Manager"])

		self.assertEqual(saved["submitter_roles"], ["Accounts Manager"])
		# Only those who may change CentHr Settings change the list
		frappe.set_user(self.hr_user)
		with self.assertRaises(frappe.PermissionError):
			settings.save_settings(self.company, 1, False, submitter_roles=[])


class TestDashboardShell(PayrollTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")

	def test_payroll_settings_editors(self):
		viewer = make_user("payroll-settings-viewer", ["Employee"])
		frappe.set_user(viewer)
		self.assertFalse(settings.can_edit())
		with self.assertRaises(frappe.PermissionError):
			settings.save_settings(self.company, 1, False)

		# A role given write access to HRMS's Payroll Settings may edit too
		def may_write_payroll_settings(doctype, ptype="read", *args, **kwargs):
			return doctype == "Payroll Settings" and ptype == "write"

		with patch.object(settings.frappe, "has_permission", side_effect=may_write_payroll_settings):
			self.assertTrue(settings.can_edit())

	def test_opens_on_the_users_default_company(self):
		frappe.defaults.set_user_default("Company", self.company)
		self.addCleanup(frappe.defaults.clear_user_default, "Company")

		self.assertEqual(settings.get_defaults()["company"], self.company)
		self.assertIn("can_submit_slips", settings.get_defaults())

	def test_queued_runs_are_counted_for_polling(self):
		self.assertEqual(api.count_queued_runs(self.scope), 0)
		entry = PayrollGenerator(self.company, START, END, "Regular").run()
		frappe.db.set_value("Payroll Entry", entry, "status", "Queued")

		self.assertEqual(api.count_queued_runs(self.scope), 1)
		self.assertEqual(api.get_tab_counts(START, END, self.company)["queued_runs"], 1)

	def test_audit_badge_counts_the_failing_checks(self):
		cards = api.audit.PayrollAudit(self.scope).run()["cards"]
		expected = sum(1 for c in cards if not c.get("info") and c["key"] != "hold" and c["count"])

		self.assertEqual(api.get_audit_issue_count(START, END, self.company), expected)


class TestCompanyAccess(PayrollTestCase):
	"""Generating payroll and marking attendance write without permission checks, so the user must be
	allowed to act for the company first."""

	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")

	def test_user_kept_to_another_company_writes_nothing_for_this_one(self):
		frappe.get_doc(
			{"doctype": "Payroll Structure Rule", "salary_structure": STRUCTURE, "auto_attendance": 1}
		).insert()
		user = make_user("payroll-other-company", ["HR Manager"])
		elsewhere = frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": user,
				"allow": "Company",
				"for_value": "_Test CentHR Elsewhere",
			}
		)
		# The other company need not exist for the user permission to keep them out of this one
		elsewhere.flags.ignore_links = True
		elsewhere.insert()

		frappe.set_user(user)
		self.assertTrue(frappe.has_permission("Payroll Entry", "create"))
		with self.assertRaises(frappe.PermissionError):
			generate_payroll_batches(self.company, START, END)
		with self.assertRaises(frappe.PermissionError):
			generate_payroll(self.company, START, END)
		with self.assertRaises(frappe.PermissionError):
			api.mark_auto_attendance(START, END, self.company)
		# Without a company, only the user's companies are marked
		self.assertEqual(api.mark_auto_attendance(START, END)["employees"], 0)


class TestConfidentialRoles(PayrollTestCase):
	"""A confidential structure can be seen by several roles."""

	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")

	def test_any_role_of_the_rule_sees_the_structure(self):
		rule = frappe.get_doc(
			{
				"doctype": "Payroll Structure Rule",
				"salary_structure": STRUCTURE,
				"confidential": 1,
				"allowed_roles": [{"role": "Accounts Manager"}, {"role": "HR Manager"}],
				"batch_name": "_Test Board",
			}
		).insert()
		hr = make_user("payroll-confidential-hr", ["HR Manager"])
		accounts = make_user("payroll-confidential-accounts", ["Accounts User"])

		self.assertNotIn(STRUCTURE, confidential.get_hidden_structures(hr))
		self.assertIn(STRUCTURE, confidential.get_hidden_structures(accounts))

		# The cached rules follow a change at once
		rule.set("allowed_roles", [])
		rule.append("allowed_roles", {"role": "Accounts User"})
		rule.save()
		self.assertIn(STRUCTURE, confidential.get_hidden_structures(hr))
		self.assertNotIn(STRUCTURE, confidential.get_hidden_structures(accounts))

		rule.delete()
		self.assertNotIn(STRUCTURE, confidential.get_hidden_structures(accounts))

	def test_renamed_structure_stays_confidential(self):
		frappe.get_doc(
			{
				"doctype": "Payroll Structure Rule",
				"salary_structure": STRUCTURE,
				"confidential": 1,
				"allowed_roles": [{"role": "Accounts Manager"}],
				"batch_name": "_Test Board",
			}
		).insert()
		accounts = make_user("payroll-confidential-renamed", ["Accounts User"])
		self.assertIn(STRUCTURE, confidential.get_hidden_structures(accounts))

		# Renaming changes the rule's link in the database, without the rule's own hooks
		renamed = frappe.rename_doc("Salary Structure", STRUCTURE, f"{STRUCTURE} Renamed")
		self.addCleanup(frappe.rename_doc, "Salary Structure", renamed, STRUCTURE)
		self.assertIn(renamed, confidential.get_hidden_structures(accounts))

	def test_a_confidential_rule_needs_a_role(self):
		rule = frappe.get_doc(
			{
				"doctype": "Payroll Structure Rule",
				"salary_structure": STRUCTURE,
				"confidential": 1,
				"allowed_roles": [],
				"batch_name": "_Test Board",
			}
		)
		with self.assertRaises(frappe.ValidationError):
			rule.insert()

# Copyright (c) 2026, Outpost Work LLP and Contributors
# See license.txt

import json
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from centhr.api.migrate.client import TargetClient
from centhr.api.migrate.generic import GenericMigrator
from centhr.api.migrate.leave_type import LeaveTypeMigrator
from centhr.api.migrate.registry import (
	LOGGER,
	SETTINGS,
	TOOL,
	get_migrator,
	get_section_doctype,
	get_sections,
)
from centhr.centhr.doctype.centhr_data_migration_tool.test_centhr_data_migration_tool import (
	fake_site,
	fake_target,
)

HOLIDAY_LIST = "_Test CentHR Migrated Holidays"
# The DocType on the CentHR site, which lacks the company and is_active that CentHR adds here
REMOTE_HOLIDAY_FIELDS = {"name", "docstatus", "holiday_list_name", "from_date", "to_date", "holidays"}
DOCTYPE = "Leave Period"
SECTION = "leave_period"
REMOTE_NAME = "_Test-CentHR-LPR-0001"


@patch("centhr.api.migrate.client.get_target", fake_target)
def fake_remote_fields(self):
	if self.doctype == "Holiday List":
		return REMOTE_HOLIDAY_FIELDS
	return set(frappe.get_meta(self.doctype).get_valid_columns())


@patch.object(GenericMigrator, "get_remote_fields", fake_remote_fields)
class IntegrationTestGenericMigration(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.company = frappe.get_all("Company", pluck="name", limit=1)[0]

	def setUp(self):
		self.clean()
		# The logger keeps added DocTypes in its options; restore them so the test leaves no trace
		options = frappe.db.get_value(
			"Property Setter", {"doc_type": LOGGER, "field_name": "doctypes", "property": "options"}, "value"
		)
		self.addCleanup(self.restore_logger_options, options)
		# DocTypes the site already added are set aside and put back, so the tests start from built-ins
		settings = frappe.get_single(SETTINGS)
		saved = [row.as_dict() for row in settings.migration_doctypes]
		self.addCleanup(self.restore_rows, saved)
		settings.migration_doctypes = [row for row in settings.migration_doctypes if row.is_standard]
		settings.append("migration_doctypes", {"reference_doctype": DOCTYPE, "date_field": "from_date"})
		settings.save()

	def restore_logger_options(self, options):
		filters = {"doc_type": LOGGER, "field_name": "doctypes", "property": "options"}
		if options is None:
			frappe.db.delete("Property Setter", filters)
		else:
			frappe.db.set_value("Property Setter", filters, "value", options)
		frappe.clear_cache(doctype=LOGGER)

	def clean(self):
		frappe.db.delete("CentHR API Logger", {"reference_name": ["in", [REMOTE_NAME, HOLIDAY_LIST]]})
		frappe.db.delete(DOCTYPE, REMOTE_NAME)
		if frappe.db.exists("Holiday List", HOLIDAY_LIST):
			frappe.delete_doc("Holiday List", HOLIDAY_LIST, force=True, ignore_permissions=True)

	def remove_row(self):
		settings = frappe.get_single(SETTINGS)
		settings.migration_doctypes = [row for row in settings.migration_doctypes if row.is_standard]
		settings.save()

	def restore_rows(self, saved):
		self.clean()
		settings = frappe.get_single(SETTINGS)
		settings.migration_doctypes = []
		for row in saved:
			keys = ("reference_doctype", "enabled", "list_fields", "duplicate_fields", "date_field")
			settings.append("migration_doctypes", {key: row[key] for key in keys})
		settings.save()

	def set_standard_row(self, section, **values):
		settings = frappe.get_single(SETTINGS)
		settings.get("migration_doctypes", {"section": section})[0].update(values)
		settings.save()

	def add_holiday_list_row(self):
		settings = frappe.get_single(SETTINGS)
		settings.append("migration_doctypes", {"reference_doctype": "Holiday List"})
		settings.save()

	def remote(self):
		return {
			"name": REMOTE_NAME,
			"doctype": DOCTYPE,
			"from_date": "2031-01-01",
			"to_date": "2031-12-31",
			"company": self.company,
			"is_active": 1,
		}

	def test_added_doctype_gets_a_tab_and_a_section(self):
		fields = frappe.get_all("Custom Field", filters={"dt": TOOL}, pluck="fieldname")
		for suffix in ("tab", "from_date", "to_date", "fetch", "summary", "table"):
			self.assertIn(f"{SECTION}_{suffix}", fields)
		# Leave Period has no employee
		self.assertNotIn(f"{SECTION}_employee", fields)

		section = next(s for s in get_sections() if s["section"] == SECTION)
		self.assertEqual(
			(section["doctype"], section["is_standard"], section["filters"]), (DOCTYPE, 0, ["from_date", "to_date"])
		)
		self.assertIsInstance(get_migrator(SECTION, self.company), GenericMigrator)

	def test_removed_doctype_loses_its_tab(self):
		self.remove_row()
		fields = frappe.get_all("Custom Field", filters={"dt": TOOL, "fieldname": ["like", f"{SECTION}_%"]})
		self.assertFalse(fields)
		self.assertRaises(frappe.ValidationError, get_section_doctype, SECTION)

	def test_fetch_filters_by_company_and_date(self):
		with patch.object(TargetClient, "request", side_effect=fake_site({}, [self.remote()])) as request:
			[row] = get_migrator(SECTION, self.company).fetch({"from_date": "2031-01-01", "to_date": "2031-06-30"})

		self.assertEqual(row["migration_status"], "Pending")
		filters = json.loads(request.call_args.kwargs["params"]["filters"])
		self.assertIn(["company", "=", self.company], filters)
		self.assertIn(["from_date", ">=", "2031-01-01"], filters)
		self.assertIn(["from_date", "<=", "2031-06-30"], filters)

	def test_migrate_creates_record_once_and_resyncs(self):
		with patch.object(TargetClient, "request", side_effect=fake_site(self.remote())):
			first = get_migrator(SECTION, self.company).migrate(REMOTE_NAME)
			second = get_migrator(SECTION, self.company).migrate(REMOTE_NAME)

		self.assertEqual(first.status, "Success", first.error)
		self.assertEqual(frappe.db.get_value(DOCTYPE, REMOTE_NAME, "to_date").isoformat(), "2031-12-31")
		self.assertEqual(second.status, "Already Exists")

		log = frappe.get_doc("CentHR API Logger", first.log)
		self.assertEqual(log.sync_method, "centhr.api.migrate.generic.migrate")
		self.assertEqual(
			json.loads(log.sync_kwargs), {"company": self.company, "name": REMOTE_NAME, "doctype": DOCTYPE}
		)

		with patch.object(TargetClient, "request", side_effect=fake_site(self.remote(), [self.remote()])):
			[row] = get_migrator(SECTION, self.company).fetch({})
			again = frappe.get_attr(log.sync_method)(**json.loads(log.sync_kwargs))
		self.assertEqual(row["migration_status"], "Success")
		self.assertEqual(again.status, "Already Exists")

	def test_turned_off_section_is_refused(self):
		for section, doctype in ((SECTION, DOCTYPE), ("salary_slip", "Salary Slip")):
			settings = frappe.get_single(SETTINGS)
			settings.get("migration_doctypes", {"section": section})[0].enabled = 0
			settings.save()
			self.assertRaises(frappe.ValidationError, get_section_doctype, section)

		# The built-in row is turned back on; the custom one goes in cleanup
		settings = frappe.get_single(SETTINGS)
		settings.get("migration_doctypes", {"section": "salary_slip"})[0].enabled = 1
		settings.save()
		self.assertEqual(get_section_doctype("salary_slip"), "Salary Slip")

	def test_invalid_rows_are_rejected(self):
		for row in (
			{"reference_doctype": "Leave Policy Detail"},
			{"reference_doctype": "Holiday List", "list_fields": "no_such_field"},
			{"reference_doctype": "Holiday List", "date_field": "holiday_list_name"},
			{"reference_doctype": DOCTYPE},
		):
			settings = frappe.get_single(SETTINGS)
			settings.append("migration_doctypes", row)
			self.assertRaises(frappe.ValidationError, settings.save)

	def test_built_in_rows_cannot_be_removed(self):
		settings = frappe.get_single(SETTINGS)
		settings.migration_doctypes = [row for row in settings.migration_doctypes if row.section != "employee"]
		settings.save()
		self.assertTrue(frappe.get_single(SETTINGS).get("migration_doctypes", {"section": "employee"}))

	def test_fields_missing_on_the_centhr_site_are_not_requested(self):
		self.add_holiday_list_row()
		rows = [{"name": HOLIDAY_LIST, "from_date": "2031-01-01", "to_date": "2031-12-31"}]
		with patch.object(TargetClient, "request", side_effect=fake_site({}, rows)) as request:
			get_migrator("holiday_list", self.company).fetch({})

		params = request.call_args.kwargs["params"]
		# Holiday List has a company only on this site; filtering on it crashes the CentHR site
		self.assertEqual(json.loads(params["filters"]), [])
		self.assertNotIn("company", json.loads(params["fields"]))

	def test_record_from_a_site_without_company_gets_the_company_and_stays_inactive(self):
		self.add_holiday_list_row()
		active = frappe.db.get_value("Holiday List", {"company": self.company, "is_active": 1}, "name")
		remote = {
			"name": HOLIDAY_LIST,
			"holiday_list_name": HOLIDAY_LIST,
			"from_date": "2031-01-01",
			"to_date": "2031-12-31",
			"holidays": [{"holiday_date": "2031-01-01", "description": "New Year"}],
		}
		with patch.object(TargetClient, "request", side_effect=fake_site(remote)):
			result = get_migrator("holiday_list", self.company).migrate(HOLIDAY_LIST)

		self.assertEqual(result.status, "Success", result.error)
		values = frappe.db.get_value("Holiday List", HOLIDAY_LIST, ["company", "is_active"], as_dict=True)
		self.assertEqual((values.company, values.is_active), (self.company, 0))
		# The company's active list is not replaced by a migrated one
		now_active = frappe.db.get_value("Holiday List", {"company": self.company, "is_active": 1}, "name")
		self.assertEqual(now_active, active)

	def test_built_in_rows_show_the_code_columns_and_match_fields(self):
		row = frappe.get_single(SETTINGS).get("migration_doctypes", {"section": "leave_type"})[0]
		self.assertEqual(row.list_fields, ", ".join(LeaveTypeMigrator.list_fields))
		self.assertEqual(row.duplicate_fields, "leave_type_name")
		self.assertFalse(row.own_matching)

	def test_built_in_columns_and_match_fields_come_from_settings(self):
		self.set_standard_row(
			"leave_type",
			list_fields="leave_type_name, include_holiday",
			duplicate_fields="leave_type_name, is_lwp",
		)
		migrator = get_migrator("leave_type", self.company)
		# The code's columns are still read; the added one joins them
		self.assertIn("include_holiday", migrator.list_fields)
		self.assertIn("max_leaves_allowed", migrator.list_fields)
		self.assertEqual(migrator.duplicate_fields, ("leave_type_name", "is_lwp"))

		section = next(s for s in get_sections() if s["section"] == "leave_type")
		self.assertEqual([c[0] for c in section["columns"]], ["leave_type_name", "include_holiday"])

	def test_built_in_section_with_own_matching_keeps_its_match_fields(self):
		self.set_standard_row("employee", duplicate_fields="employee_name")
		row = frappe.get_single(SETTINGS).get("migration_doctypes", {"section": "employee"})[0]
		self.assertTrue(row.own_matching)
		self.assertEqual(row.duplicate_fields, "employee_number")
		self.assertEqual(get_migrator("employee", self.company).duplicate_fields, ("employee_number",))

	def test_built_in_row_rejects_unknown_fields(self):
		settings = frappe.get_single(SETTINGS)
		settings.get("migration_doctypes", {"section": "leave_type"})[0].list_fields = "no_such_field"
		self.assertRaises(frappe.ValidationError, settings.save)

# Copyright (c) 2026, Outpost Work LLP and contributors
# For license information, please see license.txt

"""The sections of the Centhr Data Migration Tool.

Built-in sections have a hand-written Migrator and their tab in the tool's JSON. CentHr Settings >
Migration lists them, in migration order, and can add any other DocType: it gets a tab made of
Custom Fields on the tool and is migrated by GenericMigrator.
"""

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

from centhr.api.migrate.account import AccountMigrator
from centhr.api.migrate.additional_salary import AdditionalSalaryMigrator
from centhr.api.migrate.attendance import AttendanceMigrator
from centhr.api.migrate.cost_center import CostCenterMigrator
from centhr.api.migrate.employee import EmployeeMigrator
from centhr.api.migrate.employee_advance import EmployeeAdvanceMigrator
from centhr.api.migrate.expense_claim import ExpenseClaimMigrator
from centhr.api.migrate.base import Migrator
from centhr.api.migrate.generic import GenericMigrator, get_date_field, has_employee, split_fields
from centhr.api.migrate.kpi_result import KpiResultMigrator
from centhr.api.migrate.kpi_template import KpiTemplateMigrator
from centhr.api.migrate.kpi_uom import KpiUomMigrator
from centhr.api.migrate.leave_allocation import LeaveAllocationMigrator
from centhr.api.migrate.leave_application import LeaveApplicationMigrator
from centhr.api.migrate.leave_policy import LeavePolicyMigrator
from centhr.api.migrate.leave_policy_assignment import LeavePolicyAssignmentMigrator
from centhr.api.migrate.leave_type import LeaveTypeMigrator
from centhr.api.migrate.payment_entry import PaymentEntryMigrator
from centhr.api.migrate.payroll_entry import PayrollEntryMigrator
from centhr.api.migrate.pms_360_degree import Pms360DegreeMigrator
from centhr.api.migrate.pms_employee_relationship import PmsEmployeeRelationshipMigrator
from centhr.api.migrate.pms_form_allocation import PmsFormAllocationMigrator
from centhr.api.migrate.pms_question import PmsQuestionMigrator
from centhr.api.migrate.pms_question_form import PmsQuestionFormMigrator
from centhr.api.migrate.pms_question_trait import PmsQuestionTraitMigrator
from centhr.api.migrate.pms_questionnaire import PmsQuestionnaireMigrator
from centhr.api.migrate.pms_score_sheet import PmsScoreSheetMigrator
from centhr.api.migrate.pms_settings import PmsSettingsMigrator
from centhr.api.migrate.salary_component import SalaryComponentMigrator
from centhr.api.migrate.salary_slip import SalarySlipMigrator
from centhr.api.migrate.salary_structure import SalaryStructureMigrator
from centhr.api.migrate.salary_structure_assignment import SalaryStructureAssignmentMigrator
from centhr.api.migrate.statutory_obligation import StatutoryObligationMigrator

TOOL = "Centhr Data Migration Tool"
SETTINGS = "CentHr Settings"
TABLE_FIELD = "migration_doctypes"
LOGGER = "CentHR API Logger"
# The logger's DocType select, whose options are fixed in its JSON
LOGGER_FIELD = "doctypes"
# The tool's last field in its JSON; custom tabs follow it
LAST_TOOL_FIELD = "statutory_obligation_table"
MIGRATORS = {
	"account": AccountMigrator,
	"cost_center": CostCenterMigrator,
	"salary_component": SalaryComponentMigrator,
	"salary_structure": SalaryStructureMigrator,
	"employee": EmployeeMigrator,
	"leave_type": LeaveTypeMigrator,
	"leave_policy": LeavePolicyMigrator,
	"leave_policy_assignment": LeavePolicyAssignmentMigrator,
	"leave_allocation": LeaveAllocationMigrator,
	"leave_application": LeaveApplicationMigrator,
	"attendance": AttendanceMigrator,
	"salary_structure_assignment": SalaryStructureAssignmentMigrator,
	"additional_salary": AdditionalSalaryMigrator,
	"salary_slip": SalarySlipMigrator,
	"payroll_entry": PayrollEntryMigrator,
	"employee_advance": EmployeeAdvanceMigrator,
	"payment_entry": PaymentEntryMigrator,
	"expense_claim": ExpenseClaimMigrator,
	# PMS, in the order its records depend on each other
	"kpi_uom": KpiUomMigrator,
	"pms_question_trait": PmsQuestionTraitMigrator,
	"pms_question": PmsQuestionMigrator,
	"pms_settings": PmsSettingsMigrator,
	"pms_employee_relationship": PmsEmployeeRelationshipMigrator,
	"kpi_template": KpiTemplateMigrator,
	"kpi_result": KpiResultMigrator,
	"pms_360_degree": Pms360DegreeMigrator,
	"pms_questionnaire": PmsQuestionnaireMigrator,
	"pms_form_allocation": PmsFormAllocationMigrator,
	"pms_question_form": PmsQuestionFormMigrator,
	"pms_score_sheet": PmsScoreSheetMigrator,
	"statutory_obligation": StatutoryObligationMigrator,
}


# A built-in migrator that overrides one of these matches records by rules of its own
MATCHING_METHODS = ("get_key", "find_existing", "get_existing_names", "get_local_names")
# Labels of the columns that are not fields of the DocType
DEFAULT_COLUMNS = {"name": ("Name", "Data"), "docstatus": ("Submitted", "Check")}


def section_of(doctype: str) -> str:
	return frappe.scrub(doctype)


def has_own_matching(migrator_class) -> bool:
	return any(getattr(migrator_class, method) is not getattr(Migrator, method) for method in MATCHING_METHODS)


def code_defaults(section: str) -> dict:
	"""The columns and match fields that a built-in section has in code."""
	migrator = MIGRATORS[section]
	return {
		"list_fields": ", ".join(migrator.list_fields),
		"duplicate_fields": ", ".join(migrator.duplicate_fields),
	}


def get_rows() -> list:
	return frappe.get_single(SETTINGS).get(TABLE_FIELD) or []


def get_row(section: str):
	return next((row for row in get_rows() if row.section == section), None)


def get_section_doctype(section: str) -> str:
	"""The DocType of an enabled section. Built-in sections are enabled until a settings row turns them off."""
	row = get_row(section)
	if section in MIGRATORS:
		if row and not row.enabled:
			frappe.throw(_("{0} is turned off in CentHr Settings > Migration").format(_(MIGRATORS[section].doctype)))
		return MIGRATORS[section].doctype
	if not row:
		frappe.throw(_("Unknown section {0}").format(section))
	if not row.enabled:
		frappe.throw(_("{0} is turned off in CentHr Settings > Migration").format(_(row.reference_doctype)))
	return row.reference_doctype


def get_migrator(section: str, company: str):
	get_section_doctype(section)
	if section in MIGRATORS:
		return apply_settings(MIGRATORS[section](company), get_row(section))
	return GenericMigrator(company, get_row(section))


def apply_settings(migrator, row):
	"""The settings row's columns and match fields on a built-in migrator.
	The code's own columns are still read, since some migrators need them, e.g. the parent of an Account."""
	if not row:
		return migrator
	columns = split_fields(row.list_fields)
	if columns:
		migrator.list_fields = tuple(dict.fromkeys([*migrator.list_fields, *columns]))
	match = split_fields(row.duplicate_fields)
	if match and not has_own_matching(type(migrator)):
		migrator.duplicate_fields = tuple(match)
	return migrator


# Settings rows


def add_missing_standard_rows(settings) -> bool:
	"""Append the built-in sections that the table lacks. Rows that exist are left as they are."""
	present = {row.section or section_of(row.reference_doctype) for row in settings.get(TABLE_FIELD)}
	added = False
	for section, migrator in MIGRATORS.items():
		if section not in present:
			settings.append(
				TABLE_FIELD,
				{"reference_doctype": migrator.doctype, "enabled": 1, "is_standard": 1, "section": section},
			)
			added = True
	return fill_standard_rows(settings) or added


def fill_standard_rows(settings) -> bool:
	"""Show each built-in section's columns and match fields from code, so they can be edited.
	A section with matching rules of its own keeps the code's match fields."""
	changed = False
	for row in settings.get(TABLE_FIELD):
		section = row.section or section_of(row.reference_doctype)
		if section not in MIGRATORS:
			continue
		defaults, own = code_defaults(section), int(has_own_matching(MIGRATORS[section]))
		values = {
			"section": section,
			"is_standard": 1,
			"own_matching": own,
			"list_fields": row.list_fields or defaults["list_fields"],
			"duplicate_fields": (
				defaults["duplicate_fields"] if own else row.duplicate_fields or defaults["duplicate_fields"]
			),
			"date_field": None,
		}
		for key, value in values.items():
			if row.get(key) != value:
				row.set(key, value)
				changed = True
	return changed


def ensure_standard_rows() -> None:
	"""after_migrate: CentHr Settings > Migration lists every built-in section."""
	settings = frappe.get_single(SETTINGS)
	if add_missing_standard_rows(settings):
		settings.flags.ignore_permissions = True
		settings.flags.ignore_mandatory = True
		settings.save()
	else:
		# A migrate can change the logger's own options, which the property setter would hide
		sync_logger_options(settings)


def sync_logger_options(settings) -> None:
	"""Every migration attempt is logged under its DocType, so added DocTypes join the logger's options.
	Options are only added: older logs keep a DocType that was later removed from the settings."""
	base = frappe.db.get_value("DocField", {"parent": LOGGER, "fieldname": LOGGER_FIELD}, "options") or ""
	options = base.split("\n")
	current = (frappe.get_meta(LOGGER).get_field(LOGGER_FIELD).options or "").split("\n")
	for doctype in current + [row.reference_doctype for row in settings.get(TABLE_FIELD)]:
		if doctype and doctype not in options:
			options.append(doctype)

	value = "\n".join(options)
	if value == "\n".join(current):
		return
	if value == base:
		frappe.db.delete("Property Setter", {"doc_type": LOGGER, "field_name": LOGGER_FIELD, "property": "options"})
	else:
		make_property_setter(LOGGER, LOGGER_FIELD, "options", value, "Text", validate_fields_for_doctype=False)
	frappe.clear_cache(doctype=LOGGER)


# Custom tabs on the tool


def sync_tool_fields(settings) -> None:
	"""Give each custom section its tab on the tool, and remove the tabs of sections that are gone."""
	wanted, insert_after = {}, LAST_TOOL_FIELD
	for row in settings.get(TABLE_FIELD):
		if row.is_standard:
			continue
		fields = tool_fields(row, insert_after)
		wanted.update({field["fieldname"]: field for field in fields})
		insert_after = fields[-1]["fieldname"]

	for name, fieldname in frappe.get_all(
		"Custom Field", filters={"dt": TOOL}, fields=["name", "fieldname"], as_list=True
	):
		if fieldname not in wanted:
			frappe.delete_doc("Custom Field", name, ignore_permissions=True, force=True)

	if wanted:
		# update=True moves existing fields when sections are reordered or their filters change
		create_custom_fields({TOOL: list(wanted.values())}, ignore_validate=True, update=True)
	frappe.clear_cache(doctype=TOOL)


def tool_fields(row, insert_after: str) -> list[dict]:
	"""The fields of one section's tab, named as the built-in tabs are, so the tool's script finds them."""
	s = row.section
	meta = frappe.get_meta(row.reference_doctype)
	fields = [
		{"fieldname": f"{s}_tab", "fieldtype": "Tab Break", "label": row.reference_doctype},
		{"fieldname": f"{s}_filters_section", "fieldtype": "Section Break", "label": "Filters"},
	]
	if get_date_field(row):
		fields += [
			{"fieldname": f"{s}_from_date", "fieldtype": "Date", "label": "From Date"},
			{"fieldname": f"{s}_to_date", "fieldtype": "Date", "label": "To Date"},
			{"fieldname": f"{s}_column_break_1", "fieldtype": "Column Break"},
		]
	if has_employee(meta):
		fields.append(
			{"fieldname": f"{s}_employee", "fieldtype": "Link", "label": "Employee", "options": "Employee"}
		)
	fields += [
		{"fieldname": f"{s}_column_break_fetch", "fieldtype": "Column Break"},
		{"fieldname": f"{s}_fetch", "fieldtype": "Button", "label": "Fetch Details"},
		{"fieldname": f"{s}_records_section", "fieldtype": "Section Break", "label": "Records"},
		{"fieldname": f"{s}_summary", "fieldtype": "HTML", "label": "Summary"},
		{"fieldname": f"{s}_table", "fieldtype": "HTML", "label": "Records"},
	]
	for field in fields:
		field.update(insert_after=insert_after, is_system_generated=1)
		insert_after = field["fieldname"]
	return fields


# The tool's script


def get_sections() -> list[dict]:
	"""Every section in migration order. Custom ones carry their filters and columns for the tool's script."""
	rows = {row.section: row for row in get_rows()}
	ordered = list(rows) + [section for section in MIGRATORS if section not in rows]
	sections = []
	for section in ordered:
		row = rows.get(section)
		if section in MIGRATORS:
			config = {
				"section": section,
				"doctype": MIGRATORS[section].doctype,
				"is_standard": 1,
				"enabled": row.enabled if row else 1,
			}
			# The tool's script has the code's columns; it only needs columns that settings changed
			columns = split_fields(row.list_fields) if row else []
			if columns and columns != list(MIGRATORS[section].list_fields):
				config["columns"] = get_columns(frappe.get_meta(MIGRATORS[section].doctype), columns)
			sections.append(config)
		elif frappe.db.exists("DocType", row.reference_doctype):
			sections.append(custom_section(row))
	return sections


def custom_section(row) -> dict:
	meta = frappe.get_meta(row.reference_doctype)
	columns = get_columns(meta, GenericMigrator.get_list_fields(meta, row))
	filters = ["from_date", "to_date"] if get_date_field(row) else []
	if has_employee(meta):
		filters.append("employee")
	return {
		"section": row.section,
		"doctype": row.reference_doctype,
		"label": _(row.reference_doctype),
		"is_standard": 0,
		"enabled": row.enabled,
		"filters": filters,
		"columns": columns,
	}


def get_columns(meta, fieldnames: list[str]) -> list[list]:
	"""[fieldname, label, fieldtype] for the tool's table."""
	columns = []
	for fieldname in fieldnames:
		df = meta.get_field(fieldname)
		if df:
			columns.append([fieldname, _(df.label), df.fieldtype])
		else:
			label, fieldtype = DEFAULT_COLUMNS.get(fieldname, (frappe.unscrub(fieldname), "Data"))
			columns.append([fieldname, _(label), fieldtype])
	return columns

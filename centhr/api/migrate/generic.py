# Copyright (c) 2026, Outpost Work LLP and contributors
# For license information, please see license.txt

"""Migrate a DocType that CentHr Settings > Migration added, with no Migrator of its own.

The shared Migrator does the work: links are mapped to this site, child tables copied, the CentHR
name kept and submitted records submitted. The settings row picks the columns, the fields that find
an existing record (the name when empty) and the date field of the From/To filter.
"""

import frappe
from frappe import _
from frappe.model import default_fields, no_value_fields

from centhr.api.migrate.base import Migrator
from centhr.api.migrate.client import MigrationError

MAX_COLUMNS = 5
DATE_FIELDTYPES = ("Date", "Datetime")


class GenericMigrator(Migrator):
	def __init__(self, company: str, row):
		self.doctype = row.reference_doctype
		meta = frappe.get_meta(self.doctype)
		self.list_fields = tuple(self.get_list_fields(meta, row))
		self.duplicate_fields = tuple(split_fields(row.duplicate_fields)) or ("name",)
		self.date_field = get_date_field(row)
		self.title_field = meta.title_field or ("employee_name" if meta.has_field("employee_name") else "name")
		self.filter_by_company = meta.has_field("company")
		self.remote_fields = None
		super().__init__(company)

	@staticmethod
	def get_list_fields(meta, row) -> list[str]:
		fields = split_fields(row.list_fields)
		if not fields:
			fields = [meta.title_field] if meta.title_field else []
			fields += [df.fieldname for df in meta.fields if df.in_list_view and df.fieldname not in fields]
			fields = fields[:MAX_COLUMNS]
		# Employee filter and title, as on the built-in sections
		for fieldname in ("employee_name", "employee"):
			if meta.has_field(fieldname) and fieldname not in fields:
				fields.insert(0, fieldname)
		return fields or ["name"]

	def get_remote_fields(self) -> set[str]:
		"""The fields of the DocType on the CentHR site, which can lack fields that this site added,
		e.g. the company of a Holiday List. Filtering on a missing field crashes the CentHR site."""
		if self.remote_fields is None:
			doctype = self.client.get_doc("DocType", self.doctype)
			custom = self.client.get_all("Custom Field", [["dt", "=", self.doctype]], ["fieldname"])
			self.remote_fields = {
				*default_fields,
				*(field["fieldname"] for field in doctype.get("fields") or []),
				*(field["fieldname"] for field in custom),
			}
		return self.remote_fields

	def fetch(self, filters: dict) -> list[dict]:
		remote_fields = self.get_remote_fields()
		self.list_fields = tuple(field for field in self.list_fields if field in remote_fields)
		self.filter_by_company = self.filter_by_company and "company" in remote_fields
		checks = (("from_date", self.date_field), ("to_date", self.date_field), ("employee", "employee"))
		for key, fieldname in checks:
			if (filters or {}).get(key) and fieldname not in remote_fields:
				raise MigrationError(
					_("{0} on the CentHR site has no field {1} to filter by").format(_(self.doctype), fieldname)
				)
		return super().fetch(filters)

	def prepare(self, remote: dict) -> dict:
		"""Fields that only this site has take no local default, except the company being migrated."""
		values = super().prepare(remote)
		remote_fields = self.get_remote_fields()
		local_only = frappe.get_all("Custom Field", filters={"dt": self.doctype}, pluck="fieldname")
		for fieldname in local_only:
			df = self.meta.get_field(fieldname)
			if not df or df.fieldtype in no_value_fields or fieldname in remote_fields:
				continue
			if fieldname == "company" and df.options == "Company":
				values["company"] = self.company
			else:
				values[fieldname] = 0 if df.fieldtype == "Check" else None
		return values

	def get_section_filters(self, filters: frappe._dict) -> list:
		remote = []
		if self.date_field and filters.from_date:
			remote.append([self.date_field, ">=", filters.from_date])
		if self.date_field and filters.to_date:
			remote.append([self.date_field, "<=", filters.to_date])
		return remote

	def get_key(self, row: dict) -> tuple | None:
		if self.duplicate_fields == ("name",):
			return (row["name"],)
		return super().get_key(row)

	def find_existing(self, values: dict) -> str | None:
		if self.duplicate_fields == ("name",):
			# strip() drops the name, so match the CentHR one
			values = {**values, "name": self.remote.get("name")}
		return super().find_existing(values)

	def get_sync_kwargs(self, name: str) -> dict:
		return {**super().get_sync_kwargs(name), "doctype": self.doctype}


def migrate(company: str, name: str, doctype: str) -> frappe._dict:
	"""Resync of a CentHR API Logger entry made by this migrator."""
	from centhr.api.migrate.registry import get_migrator, section_of

	return get_migrator(section_of(doctype), company).migrate(name)


def split_fields(value: str | None) -> list[str]:
	return [part.strip() for part in (value or "").replace("\n", ",").split(",") if part.strip()]


def get_date_field(row) -> str | None:
	return (row.date_field or "").strip() or None


def has_employee(meta) -> bool:
	df = meta.get_field("employee")
	return bool(df and df.fieldtype == "Link" and df.options == "Employee")


def validate_row(row) -> None:
	"""A DocType added in CentHr Settings > Migration must be a migratable DocType with real fields."""
	meta = frappe.get_meta(row.reference_doctype)
	if meta.istable or meta.issingle or meta.is_virtual:
		frappe.throw(
			_(
				"Row {0}: {1} cannot be migrated; child tables, Single and virtual DocTypes "
				"are not records of their own."
			).format(row.idx, row.reference_doctype)
		)

	validate_fields(row, meta)

	date_field = get_date_field(row)
	if date_field:
		df = meta.get_field(date_field)
		if not df or df.fieldtype not in DATE_FIELDTYPES:
			frappe.throw(
				_("Row {0}: Date Filter Field {1} is not a Date field of {2}").format(
					row.idx, date_field, row.reference_doctype
				)
			)


def validate_fields(row, meta, allowed: tuple = ()) -> None:
	"""Columns and match fields are fields of the DocType. `allowed` are the built-in section's own,
	which may be read from the CentHR site only."""
	for label, value in ((_("Columns"), row.list_fields), (_("Match Existing By"), row.duplicate_fields)):
		for fieldname in split_fields(value):
			if fieldname in allowed or fieldname in ("name", "docstatus") or meta.has_field(fieldname):
				continue
			frappe.throw(
				_("Row {0}: {1} has no field {2} ({3})").format(row.idx, row.reference_doctype, fieldname, label)
			)

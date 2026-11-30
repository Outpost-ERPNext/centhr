"""A dashboard's table as a file: Excel, or a PDF to print."""

import frappe
from frappe import _
from frappe.utils import escape_html
from frappe.utils.pdf import get_pdf
from frappe.utils.xlsxutils import build_xlsx_response

FILE_TYPES = ("Excel", "PDF")
CELL = "border:1px solid #d1d5db;padding:4px 6px;font-size:11px;text-align:left"


def download(
	title: str,
	filters: dict[str, str | None],
	columns: list[tuple[str, str]],
	rows: list[dict],
	file_type: str,
) -> None:
	"""`columns` are (label, row key) pairs. The filters in force are written above the table."""
	if file_type not in FILE_TYPES:
		frappe.throw(_("Choose Excel or PDF."))
	chosen = [(label, value) for label, value in filters.items() if value]
	header = [label for label, _key in columns]
	data = [[row.get(key) for _label, key in columns] for row in rows]

	if file_type == "Excel":
		lines = [[f"{label}: {value}"] for label, value in chosen]
		build_xlsx_response([*lines, [], header, *data], title)
		return

	frappe.local.response.filename = f"{title}.pdf"
	frappe.local.response.filecontent = get_pdf(
		make_html(title, chosen, header, data), {"orientation": "Landscape"}
	)
	frappe.local.response.type = "pdf"


def make_html(title: str, chosen: list[tuple], header: list[str], data: list[list]) -> str:
	def cells(values: list, tag: str) -> str:
		return "".join(
			f'<{tag} style="{CELL}">{escape_html(str("" if value is None else value))}</{tag}>'
			for value in values
		)

	filters = " &middot; ".join(f"{escape_html(label)}: {escape_html(str(value))}" for label, value in chosen)
	body = "".join(f"<tr>{cells(row, 'td')}</tr>" for row in data)
	return (
		f'<h3 style="font-family:sans-serif">{escape_html(title)}</h3>'
		f'<p style="font-family:sans-serif;font-size:11px;color:#4b5563">{filters}</p>'
		'<table style="border-collapse:collapse;width:100%;font-family:sans-serif">'
		f"<thead><tr>{cells(header, 'th')}</tr></thead><tbody>{body}</tbody></table>"
	)

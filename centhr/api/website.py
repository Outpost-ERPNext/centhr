"""The Website page of the CentHR frontend: CentHR's published Web Forms."""

import frappe
from frappe.utils import strip_html

APP_MODULE = "CentHR"


@frappe.whitelist()
def get_web_forms() -> list[dict]:
	"""CentHR's published Web Forms. Only public facts: title, route, description, login."""
	forms = frappe.get_all(
		"Web Form",
		filters={"published": 1, "module": APP_MODULE},
		fields=["name", "title", "route", "introduction_text", "login_required"],
		order_by="title asc",
	)
	for form in forms:
		form.description = summary_of(form.pop("introduction_text") or "")
		form.url = f"/{form.route.lstrip('/')}"
	return forms


def summary_of(html: str, length: int = 160) -> str:
	text = " ".join(strip_html(html).split())
	return text if len(text) <= length else text[: length - 1].rstrip() + "…"

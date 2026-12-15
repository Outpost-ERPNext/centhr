"""Delivers one PMS notice: an entry on the CentHR Notifications page and an email."""

from dataclasses import dataclass
from urllib.parse import quote

import frappe
from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification
from frappe.email.doctype.email_account.email_account import EmailAccount
from frappe.utils import escape_html, get_url

from centhr.iou.notifications import employee_email
from centhr.pms import company_access


@dataclass(frozen=True)
class Person:
	"""Someone to tell. An employee without a login still gets the email."""

	user: str | None
	email: str | None

	@classmethod
	def employee(cls, name: str) -> "Person":
		return cls(frappe.db.get_value("Employee", name, "user_id"), employee_email(name))


@dataclass
class Notice:
	company: str
	subject: str
	# HTML. Values that people typed are escaped by whoever builds it
	message: str
	# A page of the CentHR UI, such as pms/kpi-results
	page: str
	document: tuple[str, str] | None = None

	def send(self, people: list[Person]) -> int:
		"""Tell each person once. Returns how many there were. A notice that fails never stops the work
		it is about."""
		people = list({person.email or person.user: person for person in people}.values())
		people = [person for person in people if person.user or person.email]
		if not people or not is_enabled(self.company):
			return 0
		try:
			self.show_in_app([person.user for person in people if person.user])
			self.email([person.email for person in people if person.email])
		except Exception:
			frappe.log_error(title=f"PMS notice not sent: {self.subject}"[:140])
		return len(people)

	def show_in_app(self, users: list[str]) -> None:
		if not users:
			return
		doctype, name = self.document or (None, None)
		# An "Alert" reaches people who caused it themselves, and leaves the email to this class
		log = {
			"type": "Alert",
			"subject": escape_html(self.subject),
			"email_content": self.message,
			"from_user": frappe.session.user,
			"document_type": doctype,
			"document_name": name,
			"link": self.path,
		}
		enqueue_create_notification(users, log)

	def email(self, addresses: list[str]) -> None:
		# A site without an outgoing email account only shows notices in the app
		if not addresses or not EmailAccount.find_default_outgoing():
			return
		url = get_url(self.path)
		for address in addresses:
			frappe.sendmail(
				recipients=[address],
				subject=self.subject,
				message=f'{self.message}<p><a href="{url}">Open in CentHR</a></p>',
			)

	@property
	def path(self) -> str:
		return f"/centhr/{quote(self.page)}"


def is_enabled(company: str) -> bool:
	"""Off for data that is being loaded, for a whole site in its site_config.json, and for a company in
	its PMS Settings. A company without PMS Settings does not use the PMS."""
	flags = frappe.flags
	if flags.centhr_migration or flags.in_import or flags.in_install or flags.in_migrate or flags.in_patch:
		return False
	if frappe.conf.disable_pms_notifications:
		return False
	return bool(frappe.db.get_value("PMS Settings", company, "send_notifications"))


# Who


def get_hr(company: str, roles: tuple = ("HR Manager",)) -> list[Person]:
	"""The HR users of the company. When it has none, Super HR."""
	users = frappe.get_all(
		"User",
		filters=[["Has Role", "role", "in", [*roles, company_access.SUPER_HR]], ["enabled", "=", 1]],
		pluck="name",
		distinct=True,
	)
	access = {user: company_access.get_companies(user) for user in users if user != "Administrator"}
	own = [user for user, companies in access.items() if companies and company in companies]
	everywhere = [user for user, companies in access.items() if companies is None]
	return [Person(user, user) for user in own or everywhere]


def get_hrbps(company: str, employee: str) -> list[Person]:
	"""The HR business partners of the employee's channel, from the company's PMS Settings."""
	channel = frappe.db.get_value("Employee", employee, "channel")
	if not channel:
		return []
	hrbps = frappe.get_all(
		"PMS Channel",
		filters={"parent": company, "parenttype": "PMS Settings", "channel": channel},
		pluck="hrbps",
	)
	return [Person.employee(hrbp) for hrbp in hrbps if hrbp]


# Texts


def make_table(headings: list[str], rows: list[tuple]) -> str:
	head = "".join(f"<th align='left'>{heading}</th>" for heading in headings)
	body = "".join(
		"<tr>"
		+ "".join(f"<td>{escape_html(frappe.cstr(value))}</td>" for value in row)
		+ "</tr>"
		for row in rows
	)
	return f"<table border='1' cellpadding='6' style='border-collapse:collapse'><tr>{head}</tr>{body}</table>"

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from centhr.pms import kpi, reminders
from centhr.pms.period import KpiMonth
from centhr.pms.testing import (
	KPI_ITEMS,
	get_fiscal_year_2031,
	make_department,
	make_employee,
	make_settings,
	make_uom,
)


class TestNotices(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.company = frappe.get_all("Company", pluck="name", order_by="creation asc", limit=1)[0]
		cls.addClassCleanup(frappe.clear_document_cache, "PMS Settings", cls.company)
		cls.fiscal_year = get_fiscal_year_2031()
		make_uom()
		make_settings(cls.company)
		department = make_department(cls.company, "_Test PMS Notices")
		cls.manager = make_employee(cls.company, "NoticeBoss", department)
		cls.employee = make_employee(cls.company, "NoticeAnn", department, cls.manager.name)

	def setUp(self):
		frappe.db.set_value("PMS Settings", self.company, "send_notifications", 1)

	def make_template(self, month: str):
		return kpi.make_template(KpiMonth(self.fiscal_year, month), self.employee.name, KPI_ITEMS).insert()

	def told(self, employee, subject: str) -> int:
		filters = {"for_user": employee.user_id, "subject": ["like", f"%{subject}%"]}
		return frappe.db.count("Notification Log", filters)

	def test_kpis_are_announced_once_until_they_change(self):
		template = self.make_template("Jan")
		template.save()
		self.assertEqual(self.told(self.employee, "for Jan"), 1)
		self.assertEqual(self.told(self.manager, "for Jan"), 1)

		template.items[0].target = 120
		template.save()
		self.assertEqual(self.told(self.employee, "for Jan"), 2)

	def test_the_employee_hears_of_a_result_when_it_is_submitted(self):
		template = self.make_template("Feb")
		template.submit()
		self.assertEqual(self.told(self.manager, "ready to fill in"), 1)
		self.assertEqual(self.told(self.employee, "ready to fill in"), 0)

		result = frappe.get_doc("KPI Result", {"kpi_template": template.name})
		result.items[0].achieved, result.items[1].achieved = 90, 4
		result.submit()
		self.assertEqual(self.told(self.employee, "is submitted"), 1)

	def test_a_company_can_switch_notices_off(self):
		frappe.db.set_value("PMS Settings", self.company, "send_notifications", 0)
		self.make_template("Mar")

		self.assertEqual(self.told(self.employee, "for Mar"), 0)

	def test_reminders_list_the_open_templates_of_this_and_last_month(self):
		self.make_template("Jun")
		with patch("centhr.pms.reminders.today", return_value="2031-07-03"):
			reminders.KpiCalendar(self.company).send(reminders.FIRST)

		self.assertEqual(self.told(self.manager, "still open"), 1)
		self.assertEqual(self.told(self.employee, "still open"), 0)

	def test_the_calendar_follows_the_freeze_day(self):
		def notices(freeze_day):
			frappe.db.set_value("PMS Settings", self.company, "kpi_freeze_day", freeze_day)
			calendar = reminders.KpiCalendar(self.company)
			return [calendar.notice_of(day) for day in (1, 2, 5, 6, 10, 11, 15, 16, 17)]

		first, final, freeze = reminders.FIRST, reminders.FINAL, reminders.FREEZE
		self.assertEqual(notices(0), [None, first, first, final, final, final, final, freeze, None])
		self.assertEqual(notices(10), [None, first, first, final, final, freeze, None, None, None])

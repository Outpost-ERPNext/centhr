"""Payroll Entry of CentHR: the journal entries payroll books are saved as drafts.

HRMS submits the salary accrual and the employer contribution entries as soon as the salary slips are
submitted. CentHR saves them instead, so Accounts reviews and submits them, and the payment is made from
the Payment Dashboard."""

import frappe
from hrms.payroll.doctype.payroll_entry.payroll_entry import PayrollEntry


class CentHRPayrollEntry(PayrollEntry):
	def make_journal_entry(self, *args, **kwargs):
		kwargs["submit_journal_entry"] = False
		return super().make_journal_entry(*args, **kwargs)

	def on_cancel(self):
		super().on_cancel()
		self.delete_draft_journal_entries()

	def delete_draft_journal_entries(self):
		"""HRMS cancels only the submitted entries of a cancelled run; a draft one would be left to be
		submitted later against salaries nobody is paid."""
		drafts = frappe.get_all(
			"Journal Entry Account",
			{"reference_type": self.doctype, "reference_name": self.name, "docstatus": 0},
			pluck="parent",
			distinct=True,
		)
		for name in drafts:
			frappe.delete_doc("Journal Entry", name, ignore_permissions=True, force=True)

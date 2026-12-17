---
title: Statutory Compliance
order: 6
---

# Statutory Compliance

A statutory obligation is an amount that the company must pay to an authority, for example tax or pension deducted from salaries. The Compliance tab of the [Payroll Dashboard](payroll-dashboard) shows what each obligation accrued in the cycle, what was paid and when it is due.

## Where the list comes from

The list has a row for each obligation of the company. It also has a row for each liability account that payroll books a salary component to, even if nobody set it up. CentHR names such a row after the salary component and gives it the usual deadline. To change the name or the deadline, select the name of the row and save the form. To hide a row, save it as **Disabled**.

To use the list of obligations from the site of the company, open the **Statutory Obligation** tab of the [Data Migration Tool](../administration/data-migration). Do this before you save a suggested row. The tool does not change an obligation that CentHR has already.

## Set up an obligation

Select **Configure obligations** on the Compliance tab. A dialog lists the obligations of the company. For each obligation, the list shows the deadline rule, for example **Monthly · day 10** or **Monthly · 7 working days after the cycle**, and the linked accounts. Select **Add obligation** to create one, or **Edit** to change one. You can also disable or delete an obligation. Select **Desk** to open the list of obligations in Desk. If you do not have permission to change obligations, the list is read-only.

Create one record for each obligation:

| Field | Value |
|---|---|
| **Obligation** | The name, for example PAYE or Pension |
| **Company** | The company that owes it |
| **Liability Accounts** | The accounts where payroll books the amount, for example the employee and the employer pension accounts. Each must be a plain liability account, not a payable party account. The first is the primary account |
| **Payment Account** | The bank or cash account that pays it |
| **Frequency** | Monthly, Quarterly, Bi-Annually, Yearly or No deadline |
| **Due Rule** | For a monthly obligation: **Day of month**, a day of the month after the period, or **Working days after cycle end** |
| **Working Days After Cycle End** | For the working-days rule: how many working days after the last day of the period, for example 7 |
| **Due Day** | The day of the month when payment is due. 31 means the last day of the month |
| **Due Months** | For a quarterly, bi-annual or yearly obligation: the months when payment is due. For quarter ends, enter 3, 6, 9, 12 with due day 31 |

In the dialog, select **Add account** to link another liability account. An obligation that was set up with one account keeps it as its primary account.

## Select the period

The tab opens on the pay cycle of the dashboard. To see other dates, for example a quarter:

1. Select the first and the last date in **Period**.
2. Select **Apply Filter**.

The label on the right shows **Custom period** and the dates. Select **Reset to Cycle** to go back to the pay cycle.

## Read the list

| Column | Meaning |
|---|---|
| **Payable (Cr)** | What the payroll of the period accrued to the liability accounts, and what other vouchers credited to them in the period |
| **Accrual vouchers** | The vouchers that booked these credits |
| **Remitted (Dr)** | What was paid from the liability accounts in the period |
| **Payment details** | The vouchers that paid it. **Unpaid** means that nothing was paid |
| **Balance** | Payable less remitted. **Over-remitted** shows how much more was paid than accrued |
| **Due deadline** | The date of the next deadline for a monthly obligation, or the due months for the others |

The payroll of the period is the accrual journal entries of its submitted salary slips and of its payroll entries. They count even when they are posted after the period, for example on payout day. A debit in such a journal entry reduces what it accrued; it is not a remittance. A payroll entry of another period does not count, even when its journal entry is posted in this period.

The cards above the list show the totals of all obligations and the worst deadline status. Select a column heading to sort the list.

## Deadlines

A monthly obligation falls due in the month after the period, on its due day. With the rule **Working days after cycle end**, it falls due that many working days after the last day of the period. CentHR does not count the holidays of the company's default holiday list. Past the end of that list, or when the company has none, it does not count Saturdays and Sundays.

Other obligations fall due in their next due month. A quarterly obligation falls due in the first due month after the month in which the period ends. An obligation with the frequency **No deadline** shows **Nil** and is never overdue.

| Deadline status | Meaning |
|---|---|
| **Settled** | Nothing is outstanding |
| **On Track** | The deadline is more than 7 days away |
| **Due Soon** | The deadline is in 7 days or less |
| **Overdue** | The deadline has passed and an amount is outstanding |

A banner above the cards names the obligations that are overdue or due soon. The **Compliance** tab also shows their number next to its name.

## See where the amount comes from

Select **Breakdown** next to the name of the obligation. The dialog shows each employee and the salary components that payroll books to the liability accounts of the obligation, from the submitted salary slips of the period.

- **From salary slips** is the total of these components. It includes the employees that you may not see, for example those on a confidential salary structure, but the list shows only the employees that you may see.
- **Booked without a slip** is what the ledger holds on the accounts and no salary slip explains, for example a manual journal entry. The vouchers that booked it outside the payroll show under the cards. Select one to open it.
- **Payable in the period** is the sum of the two.

Select **Export (Excel)** to download the breakdown. CentHR finds the components by their account, not by their name. Set the account of each salary component for the company. For an employer contribution, CentHR uses the liability account of the component.

## See the vouchers and the payment requests

Select the number of vouchers, the payment vouchers or the payment request status on the row. The dialog lists each accrual voucher and each payment voucher of the period with its type, date and amount. **Payroll** marks an accrual journal entry of the period's payroll. Use the search box to find a voucher by its number, type or date. Select a voucher to open it in Desk. The dialog also lists the payment requests of the obligation with their status.

## Pay an obligation

1. On the Compliance tab, select **Request payment** on the row. The dialog shows what is payable, remitted and outstanding in the period.
2. Optional: change the **Purpose**. When it is empty, CentHR uses the name of the obligation and the period.
3. When the salary slips of the period carry the obligation, **Pay by employee schedule** is selected and lists each contributing employee with their amount. All employees are selected. Clear the employees whose share you do not pay now, or use the filter with **Select all** and **Deselect all**. Select **Unallocated** to also pay what was booked without a salary slip. The amount is the total of the selected rows. To enter an amount yourself, clear **Pay by employee schedule**.
4. Check the account in **Pay from**.
5. Optional: enter the challan or remittance number in **Payment reference**.
6. Select **Request payment**.

CentHR creates a Payment Request Form with the status **Pending Approval**. With an employee schedule, the form lists the employees and their amounts in **Employee Schedule**, for the approver. CentHR reads the amounts again from the salary slips. A user with the role Accounts Manager or System Manager approves or rejects it in the dialog of the row. A rejection needs a reason.

After the approval, CentHR creates a draft bank entry. When the obligation has several liability accounts, the bank entry debits the amount of each employee in the schedule to the accounts where their salary components are booked. The rest, for example the unallocated amount or a request without a schedule, is debited to each account up to what it still holds for the period, in the order of the accounts. What is left is debited to the primary account. The payment reference becomes the reference number of the bank entry. Accounts reviews and submits it. The payment request then gets the status **Paid**. An obligation has one open payment request at a time.

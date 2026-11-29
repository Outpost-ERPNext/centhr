---
title: Statutory Compliance
order: 6
---

# Statutory Compliance

A statutory obligation is an amount that the company must pay to an authority, for example tax or pension deducted from salaries. The Compliance tab of the [Payroll Dashboard](payroll-dashboard) shows what each obligation accrued in the cycle, what was paid and when it is due.

## Set up an obligation

Select **Configure obligations** on the Compliance tab. A dialog lists the obligations of the company. For each obligation, the list shows the deadline rule, for example **Monthly · day 10**, and the linked accounts. Select **Add obligation** to create one, or **Edit** to change one. You can also disable or delete an obligation. Select **Desk** to open the list of obligations in Desk. If you do not have permission to change obligations, the list is read-only.

Create one record for each obligation:

| Field | Value |
|---|---|
| **Obligation** | The name, for example PAYE or Pension |
| **Company** | The company that owes it |
| **Liability Account** | The account where payroll books the amount. It must be a plain liability account, not a payable party account |
| **Payment Account** | The bank or cash account that pays it |
| **Frequency** | Monthly, Quarterly, Bi-Annually or Yearly |
| **Due Day** | The day of the month when payment is due |
| **Due Months** | For a frequency other than Monthly: the months when payment is due |

## Select the period

The tab opens on the pay cycle of the dashboard. To see other dates, for example a quarter:

1. Select the first and the last date in **Period**.
2. Select **Apply**.

The label on the right shows **Custom period** and the dates. Select **Reset to cycle** to go back to the pay cycle.

## Read the list

| Column | Meaning |
|---|---|
| **Payable (Cr)** | What the ledger credited to the liability account in the period |
| **Accrual vouchers** | The number of vouchers that booked these credits |
| **Remitted (Dr)** | What was paid from the liability account in the period. **Unpaid** means that nothing was paid |
| **Balance** | Payable less remitted |
| **Due deadline** | The date of the next deadline, and how many days are left or late |

The cards above the list show the totals of all obligations and the worst deadline status.

## Deadlines

A monthly obligation falls due in the month after the period. Other obligations fall due in their next due month.

| Deadline status | Meaning |
|---|---|
| **Settled** | Nothing is outstanding |
| **On Track** | The deadline is more than 7 days away |
| **Due Soon** | The deadline is in 7 days or less |
| **Overdue** | The deadline has passed and an amount is outstanding |

A banner above the cards names the obligations that are overdue or due soon. The **Compliance** tab also shows their number next to its name.

## See where the amount comes from

Select **Breakdown** next to the name of the obligation. The dialog shows each employee and the salary components that payroll books to the liability account of the obligation, from the submitted salary slips of the period.

- **From salary slips** is the total of these components.
- **Booked without a slip** is what the ledger holds on the account and no salary slip explains, for example a manual journal entry.
- **Payable in the period** is the sum of the two.

Select **Export (Excel)** to download the breakdown. CentHR finds the components by their account, not by their name. Set the account of each salary component for the company.

## See the vouchers and the payment requests

Select the number of vouchers, the payment vouchers or the payment request status on the row. The dialog lists each accrual voucher and each payment voucher of the period with its type, date and amount. Select a voucher to open it in Desk. The dialog also lists the payment requests of the obligation with their status.

## Pay an obligation

1. On the Compliance tab, select **Request payment** on the row.
2. Check the amount and the account in **Pay from**. The dialog shows what is payable, remitted and outstanding in the period.
3. Optional: enter the challan or remittance number in **Payment reference**.
4. Select **Request payment**.

CentHR creates a Payment Request Form with the status **Pending Approval**. A user with the role Accounts Manager or System Manager approves or rejects it in the dialog of the row. A rejection needs a reason.

After the approval, CentHR creates a draft bank entry. The payment reference becomes the reference number of the bank entry. Accounts reviews and submits it. The payment request then gets the status **Paid**. An obligation has one open payment request at a time.

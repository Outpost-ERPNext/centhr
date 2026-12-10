---
title: Run Payroll
order: 4
---

# Run Payroll

You generate and run payroll on the **Payroll Processing** tab of the [Payroll Dashboard](payroll-dashboard). A payroll run is one payroll entry for one company and one pay cycle. You move it forward one step at a time. Nothing is paid until Accounts submits the bank entry.

![The Payroll Processing tab](../images/29-payroll-processing.png)

```mermaid
flowchart LR
    A["Pre-Check Audit"] --> B["Generate payroll"]
    B --> C["Draft salary slips"]
    C --> D["Review, recalculate<br/>or delete slips"]
    D --> E["Submit salary slips"]
    E --> F["Make bank entry<br/>(draft)"]
    F --> G["Accounts submits<br/>the bank entry"]
```

## Before you start

1. Make sure every active employee has a salary structure assignment. See [Salary Structure Assignments](salary-structure-assignments).
2. Make sure attendance and leave for the cycle are complete.
3. Make sure the company has a **Default Payroll Payable Account**. CentHR shows "Set the Default Payroll Payable Account of company … first" if it is empty.
4. Open the **Pre-Check Audit** tab and fix the problems that it shows.

To generate payroll, your role needs permission to create and submit Payroll Entry. Without it, the **Generate** button does not show.

## Select the company and the cycle

1. In the menu, select **Payroll > Payroll Processing > Payroll Dashboard**.
2. Select the company. You must select one company to generate payroll.
3. Select the year and the pay period. Use the arrows to go to the previous or next period.
4. Check the **Cycle** label. It shows the first and the last day of the cycle.
5. Open the **Payroll Processing** tab.

## The Payroll Processing tab

The tab has three parts:

- **Totals:** total headcount, gross pay, deductions and net pay of the cycle. Each card shows the change against the last cycle.
- **Payroll entries:** the payroll runs of the cycle, with the **Generate** button.
- **Salary slips:** the slips of the cycle, with filters and actions.

## Generate payroll

1. In **Payroll entries**, read the line "*n* active employees with a salary structure have no slip yet." These are the employees the new run pays.
2. Select **Generate**, then a batch, or **All batches**.
3. Read the confirmation. It names the company, the cycle and the number of employees.
4. Select **Generate**.

CentHR creates a monthly payroll entry for the cycle and submits it. HRMS then creates a draft salary slip for each employee. The entry uses the cost center and default bank account of the company.

Before it creates the entry, CentHR:

- Marks the attendance that the auto-attendance rules of the company ask for. See [Mark attendance automatically](payroll-dashboard#mark-attendance-automatically).
- Schedules overdue employee advances for deduction, for the regular batch.

The confirmation message says how many days of attendance were marked and how many advances were scheduled.

### More than one payable account or currency

The salary structure assignment of each employee names a payroll payable account and a currency. HRMS pays one account and one currency in each payroll entry. When the employees of a batch use more than one, CentHR creates one payroll entry for each account and currency. The confirmation says how many entries it creates. For a currency other than the company currency, CentHR uses the exchange rate of the cycle's end date. Add a **Currency Exchange** first.

### Generate again in the same cycle

You can generate a batch again, for example for an employee who joined late or got a salary structure after the run. The new payroll entry pays only employees who:

- Have no salary slip in the cycle.
- Are not on another payroll entry of the company that overlaps the cycle.

The menu shows "*Batch*: *n* remaining" and "Adds a supplementary payroll entry". When nobody is left, the batch is not available.

If a slip of an employee on a payroll entry was deleted, do not generate again. Select **Create *n* missing slips** on the run card instead.

For more than 30 employees, HRMS creates the slips in the background. The run card shows "Working in the background. This updates by itself." Wait until the message goes away.

For 30 employees or fewer, HRMS creates the slips at once. If a slip cannot be created, the payroll entry is not kept, and the message shows why, for example a salary component without an account. Fix the cause and generate again.

### Batches

**Generate** offers each batch on its own, and **All batches** when more than one batch has employees waiting:

| Batch | Pays |
|---|---|
| **Regular payroll** | Employees who are still with the company |
| **Exited employees** | Employees whose relieving date is in the cycle |
| A confidential batch | Employees on a confidential salary structure, also those who left in the cycle. Only users with the role of the structure see this batch. See [Payroll settings](payroll-dashboard#payroll-settings) |

Each batch has its own payroll entry.

**All batches** generates the standard batches and every confidential batch you can see, one after the other. A batch with nobody waiting is skipped. A batch that fails does not stop the others: its error shows in a message and nothing of that batch is kept. When a batch has several payroll entries, for example one per payroll payable account, and one of them fails, the entries made before it are kept and the message names them.

You can generate payroll only for a company that you have access to. The attendance that is marked automatically and the overdue advances that are scheduled before the first batch are kept even when a batch fails.

A batch is not available when:

- No company is selected.
- No employee of the batch is left without a slip.

## The run card

Each payroll entry has a card. The card shows:

- The entry number. Select it to open the payroll entry.
- The status and the number of employees.
- The batch, if it is not the regular batch.
- Five stages: **Salary slips created**, **Salary slips submitted**, **Payment requested**, **Payment approved** and **Bank entry made**. A green tick marks a stage that is done.
- The button for the next step.
- The payment request of the run, with its status, amount and the people who requested and approved it.
- **Payout list**: the employees of the run with their bank, account number and net pay. Employees paid by bank without an account number show in red. Select **Export (Excel)** to download the list.
- The bank entries that the run made, as Draft or Submitted. Select one to open it in Desk.

If the cycle has more than one status of payroll entry, a filter above the cards shows the entries of one status.

## Steps of a run

The card shows one step button at a time.

| Button | What it does |
|---|---|
| **Submit payroll** | Shows only for a draft payroll entry. Submits the entry and creates the draft salary slips. |
| **Create salary slips** | Shows when a submitted entry has no slips. Creates the slips again. |
| **Book accrual** | Shows when slips of the run were submitted without their accrual, for example one by one in Desk. Books the payroll accrual journal entry for those slips. A slip with nothing that goes into the accounts never gets an accrual, so it does not show this step. |
| **Submit salary slips** | Submits all draft slips of the run. This books the payroll accrual. You cannot change the slips after this step. If you cannot submit salary slips, the button is not available. When every slip was already submitted, for example one by one in Desk, the step only marks the slips of the run as submitted. |
| **Request payment** | Creates a Payment Request Form for the salaries of the run. Accounts approves or rejects it. |
| **Make bank entry** | Shows after the payment request is approved. Creates a draft bank entry that pays the salaries. |
| **Release withheld salaries** | Shows when the run has submitted salary slips with the status **Withheld** and a bank entry. Creates the bank entry for the withheld salaries. |

A confirmation shows before each step.

**Create *n* missing slips** shows next to the step button when employees on a submitted payroll entry have no salary slip, for example after you deleted a negative draft. It creates their slips again on the same entry.

## Review the salary slips

Do this before you select **Submit salary slips**.

1. Under **Salary slips**, select **Draft** to show the draft slips. **Failed** shows the slips of payroll entries that failed.
2. Check the work days, absent days, leave without pay (LWP), pay days, gross pay, deductions and net pay of each slip. Absent days show in red. A net pay of zero or less shows in red.
3. To find a slip, search by name, ID, department, designation, salary structure, branch or bank, or filter by department.
4. Select a column header to sort by it. Select it again to reverse the order, and a third time to stop sorting.
5. Select a row to open the slip.

An alert lists the slips that pay a net amount with zero payment days. Select a name to open its slip.

If employees checked in on days without attendance, or on days marked Absent, an alert shows above the payroll entries. Payroll does not pay those days. Select **Sync attendance now** to mark them Present, then recalculate the draft slips. Select **Open Pre-Check** to look at the days first.

### Choose the columns

Select **Columns** to choose the columns of the table. The employee, status and net pay always show. The choices are in groups: days, pay, employee, slip and banking. Select a preset to start from:

| Preset | Columns |
|---|---|
| **Default** | Work days, absent days, LWP, pay days, gross pay and deductions |
| **HR view** | Designation, branch, employment type, date of joining, grade and days |
| **Banking** | Mode of payment, bank, account number, gross pay and deductions |
| **All** | Every column |

Your choice is kept in this browser.

To correct a draft slip:

- Select the recalculate icon on the row to compute the slip again. Do this after you change attendance, leave or a salary structure assignment.
- Select the delete icon on the row to delete the slip.

To act on many slips, select them with the checkboxes. Then select **Submit**, **Recalculate** or **Delete**. These actions change only draft slips.

Select **Recalculate drafts (*n*)** to compute every draft slip of the cycle again, for example after you marked attendance for many employees. More than 50 drafts are recalculated in the background. Refresh after a few minutes.

If draft slips have a net pay below zero, **Delete *n* negative drafts** shows. It deletes these drafts. See [Payroll Dashboard](payroll-dashboard#delete-negative-draft-slips).

Select **Export (Excel)**, then **Payroll sheet** or **Salary register**. Both have the slips that the table shows, in the same order.

The **Salary register** has the employee, the days, a column for each earning, gross pay, a column for each deduction, total deductions and net pay. The totals row adds up the rows that the filter of the sheet shows.

The **Payroll sheet** has one row for each salary slip:

| Column | Value |
|---|---|
| **Emp ID** | The employee ID |
| **Employee Name** | The name of the employee |
| **Department** | The department on the salary slip |
| **Work Days** | The working days of the cycle |
| **Pay Days** | The days that the slip pays |
| **Gross Pay** | The pay before deductions |
| **Total Deductions** | The sum of the deductions |
| **Net Pay** | Gross pay less total deductions |
| **Remarks** | Empty, for your own notes |

The **Emp ID** and **Net Pay** columns are highlighted. You can upload the same sheet in **Reconcile with Excel**, because its column headers are recognised.

### Reconcile with Excel

Select **Reconcile with Excel** to compare the slips with the master sheet of the cycle. The template of the master sheet has the columns Employee ID, Employee Name, Department, Payment Days, Gross Pay, Total Deduction, Net Pay and Remarks. To start from the slips, export the payroll sheet and upload it with your changes.

After you upload a sheet:

- The **Excel** line above the table shows the matched slips, the discrepancies and the employees missing in ERP. Select matched or discrepancies to filter the table. Select missing in ERP to open the reconciliation on those employees.
- An **Excel** column shows the status of each slip. Select it to open the reconciliation on that employee.
- A row with a discrepancy has a red background. Pay days that differ show an amber asterisk, and a net pay that differs shows **≠**. Point at it to see both figures.
- The text of the **Remarks** column shows as a note in the reconciliation and in the quick view of the slip.

In the reconciliation, select an employee ID to open the employee, or **Slip** to open the salary slip in a new tab. The components of an employee show the paid days of ERP against the sheet. Select **Map columns** when the sheet uses its own column headers.

## Submit the salary slips

To submit salary slips, your role needs permission to submit Salary Slip. When **Payroll settings** lists the roles that can submit salary slips, you also need one of them. See [Who can submit salary slips](payroll-dashboard#who-can-submit-salary-slips).

1. On the run card, select **Submit salary slips**.
2. Select **Continue**.

You can also select slips in the table and select **Submit**. The slips of each payroll entry are submitted together, and the payroll accrual journal entry of the entry is booked with them. If one slip cannot be submitted, none of the slips of that entry are submitted. Slips with a net pay below zero are skipped. The run moves to **Request payment** only when the entry has no draft slip left.

## Pay the salaries

Accounts approves the payment before the bank entry is made.

1. On the run card, select **Request payment**.
2. In **Pay from**, select the bank or cash account. It must be an account of the same company.
3. Select **Continue**.

CentHR creates a Payment Request Form with the status **Pending Approval**. The amount is what the accrual journal credited to payroll payable for the run, without the withheld salaries. A run has one payment request at a time.

A user with the role Accounts Manager or System Manager decides on the request. On the run card, they select **Approve** or **Reject**. A rejection needs a reason. After a rejection, you can correct the cause and select **Request payment** again.

After the approval:

1. On the run card, select **Make bank entry**.
2. Check the account in **Pay from**.
3. Select **Continue**.

CentHR creates the bank entry as a draft journal entry. Accounts reviews and submits it in Desk. The payment request then gets the status **Paid**.

The **Make Bank Entry** button of the Payroll Entry form in Desk does not ask for a payment request. Use the run card.

## Pay withheld salaries

A salary put on hold on the **Pre-Check Audit** tab gets a salary slip with the status **Withheld**. The first bank entry does not pay it.

When you are ready to pay these salaries:

1. On the run card, select **Release withheld salaries**.
2. In **Pay from**, select the account.
3. Select **Continue**.

CentHR creates a second draft bank entry for the withheld salaries. Accounts reviews and submits it.

## When a step fails

If a step fails, the run status is **Failed** and the card shows the error in red. Fix the cause, then select the step button again. If no salary slips were created, the button is **Create salary slips**. If the slips were not submitted, it is **Submit salary slips**.

For example, "Added tax components from the Salary Component master as the salary structure didn't have any tax component" means that the salary structure has no tax component. Add it to the salary structure, then recalculate the slips.

## Cancel a run

1. On the run card, select **⋯ > Cancel payroll**.
2. Confirm.

CentHR deletes the salary slips of the run and cancels its journal entries. It closes an open payment request of the run. A submitted bank entry blocks the cancellation: cancel the bank entry first. Only users who can cancel Payroll Entry see this option.

CentHR sends each payroll entry to the site of its company.

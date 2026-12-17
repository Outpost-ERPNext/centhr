---
title: Payroll Dashboard
order: 3
---

# Payroll Dashboard

The Payroll Dashboard shows one company and one pay cycle. All its tabs use the company and the cycle that you select at the top.

In the menu, select **Payroll > Payroll Processing > Payroll Dashboard**.

At the top, select the company, the year and the pay period. The **Cycle** label shows the first and the last day of the cycle. To generate payroll, you must select one company.

The pay cycle follows the payroll settings of the company. For example, a cycle can run from the 20th of one month to the 19th of the next. A cycle is named after the month it ends in, so the period list shows, for example, **December · 20 Nov – 19 Dec**.

When you open the dashboard:

- It shows your default company, or the only company you can see. You can still select **All companies**. With all companies, the cycles are calendar months.
- It shows the cycle that ends in the current month. For example, on 25 December with cycles from the 20th, it shows 20 November to 19 December, the cycle that you pay after its cut-off.
- A link to the dashboard with a cycle in it opens that cycle.

## Tabs

| Tab | What it shows |
|---|---|
| **Pre-Check Audit** | Problems to fix before you run payroll, per employee |
| **Employees** | The employees in the cycle, with their structure and pay |
| **Attendance** | The attendance of each employee, as payroll will count it |
| **Payroll Processing** | The totals of the cycle against the last cycle, the payroll runs and the salary slips. You generate and run payroll here. See [Run Payroll](run-payroll) |
| **Analytics** | The executive salary breakdown, payroll by department, component and employee, over months, and against the accounts. See [Analytics](#analytics) |
| **Advances & Deductions** | Employee advances not yet recovered, and the deductions of this cycle |
| **Reports** | The HR and payroll reports that you can open, by category |
| **Compliance** | Statutory obligations, payments and deadlines. See [Statutory Compliance](compliance) |

Select **Refresh** to load the data of the open tab, the employees and the counts again. The button shows that it is loading until they are loaded. The other tabs load again when you open them.

While a payroll entry of the cycle is queued, the dashboard checks it again every 3 seconds, whatever tab is open. When no entry is queued anymore, the open tab loads again.

Some tabs show a count next to their name:

| Tab | The count shows |
|---|---|
| **Pre-Check Audit** | The number of checks that found a problem, or **Clear** when every check passed. It shows even when you open the dashboard on another tab |
| **Employees** | The active employees in the cycle |
| **Payroll Processing** | The salary slips of the cycle |
| **Advances & Deductions** | The advances that are not yet recovered |
| **Compliance** | The obligations that are past their deadline. When none is, the obligations that are due within 7 days |

## Quick views

A quick view opens on top of the dashboard, so you do not leave the tab.

Select the name of an employee on any tab to see the employee:

- The header shows the employee ID, the status, the monthly base salary, the payroll status of the cycle and the net pay.
- The cards show the salary structure, the bank details, the employment details and the contact details.
- **Salary slip of this cycle** shows the work days, absent days, days of leave without pay (LWP) and paid days, and then every earning and deduction of the salary slip.
- The bottom line shows gross pay less total deductions as the net payable.

Select a salary slip on the **Payroll Processing** tab to see the salary slip:

- The header shows the gross pay, the deductions and the net pay.
- **Master Excel comparison** shows the net pay and the paid days of the salary slip against the master sheet of the cycle. It shows only when you uploaded a master sheet. Select **Open reconciliation** to see all employees.
- The bottom line shows gross pay less total deductions as the net payable.
- **Master sheet note** shows the text of the Remarks column of the master sheet for the employee.
- When the employee was not present on some days of the slip, the slip shows "*n* days not present". Select **View dates** to see the dates, grouped by status and leave type.
- For a draft salary slip, select **Recalculate** or **Delete slip**. After a recalculation the quick view stays open and shows the new figures. Select **View salary slip** to open the full salary slip.

## Attendance

The **Attendance** tab shows the attendance of each employee in the cycle, as payroll counts it. Select **Summary** or **Register**.

**Summary** has a row for each employee with the working days, present, work from home, half days, paid leave, leave without pay, absent and unmarked days, the days awaiting approval, the paid days and the status of the salary slip. Select a card above the table to show only the employees it counts. Select a row to open the employee.

**Register** has a column for each day of the cycle and a code for each employee and day:

| Code | Day |
|---|---|
| **P** | Present |
| **WFH** | Work from home |
| **HD** | Half day |
| **L** | Paid leave |
| **LWP** | Leave without pay |
| **A** | Absent |
| **PLA** | Leave application awaiting approval |
| **ARR** | Attendance request awaiting approval |
| **-** | Unmarked |
| **WO** | Holiday or weekly off |

The cards above the register show the totals of the employees shown, and the average attendance. An amber outline marks a day on which the employee checked in but has no attendance, or is marked Absent. Select an unmarked, absent, half or pending day to see the employee's attendance dates. Select another day to open its attendance record.

### Check-in mismatch

When employees checked in on days without attendance, or on days marked Absent, the tab shows a **Check-in mismatch** card and column, and an alert. Select **Sync *n* days** to mark those days Present from the check-ins. An Absent day is cancelled and amended. You need permission to create Attendance.

### Actions and export

On each row, select the calendar icon to see the dates that need a look, and to mark attendance from there. Select the list icon to open the employee's attendance records of the cycle.

Select **Export (Excel)** to download the summary or the register, with the employees the tab shows.

## Pre-Check Audit

Run the audit before every payroll run. Each card counts the employees who fail one check. Select a card to see those employees. Each card shows the columns of its check: for example the salary slip and its amounts on **Negative Salary Safeguard**, and the joining date and base on **New Joiners**.

The audit covers the employees of the cycle: they joined on or before its last day, and they have no relieving date or one on or after its first day. An employee who joins next month, or whose relieving date has passed, is not in the audit or on the **Employees** tab.

| Check | Flags an employee when |
|---|---|
| **Missing Salary Structure** | The employee has no salary structure. This includes an employee who leaves in the cycle and is still due a last salary |
| **Inactive Salary Structure** | The salary structure of the employee is inactive or not submitted. Payroll skips the employee |
| **New Joiners** | The employee joined in this cycle without a salary structure |
| **Pending Leave Applications** | A leave application in this cycle waits for approval. The row lists each application with its leave type, dates and days, and links to it |
| **Attendance & Absences** | The employee has unmarked or absent days in the cycle, or days in a request that waits for approval. Half days show as information only |
| **Check-in vs Attendance** | The employee checked in on a working day that has no attendance, or that is marked Absent |
| **Negative Salary Safeguard** | The salary slip has a net pay of zero or less. If the slip recovers an advance, the row shows the amount |
| **Accounting Dimensions** | The employee has no department, no channel or no payroll cost center. The row names what is missing |
| **Bank Details** | The employee is paid by bank and has no account number |
| **On Hold** | The salary of the employee is on hold in this cycle |

A site without channels does not check the channel. The payroll cost center comes from the employee or, if the employee has none, from the department.

An employee on hold is not paid in this cycle. The check cards and **Action needed** do not count them, but their row still shows what is wrong. You find them on the **On Hold** card.

Search finds an employee by name, ID, department, designation, salary structure, the reason for a hold, or the number of a leave application.

Select **Re-run audit** after you fix the problems.

### Days that wait for approval

A day without attendance is not unmarked when an open leave application or a draft attendance request covers it. The audit and the **Attendance** tab count such a day as "awaiting approval". The approver must approve or reject the request.

### Attendance dates

On the **Attendance & Absences** and **Check-in vs Attendance** cards, select a chip such as **Unmarked 3 days** to see the dates. A calendar of each month of the cycle shows the days that are unmarked, absent, half days, checked in without attendance, waiting for approval, or holidays. Point at a day to see its check-in and its attendance. From the calendar, select **Mark attendance** or **Create attendance from check-ins**.

### Mark attendance

On the **Attendance & Absences** card, select **Mark attendance** on the row. The dialog lists the working days of the cycle, up to today, that have no attendance or are marked Absent.

- Days with a check-in start as Present. Select **Every working day Present** to mark all listed days Present, or **Set every day to** to choose another status. Check the list before you save: this also changes recorded absences.
- Select **Show holidays** to list holidays too, for example to record work on a holiday.
- Days in an open leave application or attendance request show with a lock and a link to the request. Their approver decides them, so you cannot mark them here. Select **Send reminders** to remind the approver.

### Create attendance from check-ins

CentHR marks an employee Present when they check in. A check-in can still miss its attendance, for example when it was imported, when it skips auto attendance, or when the day was marked Absent before. The **Check-in vs Attendance** card lists these employees.

Select **Create attendance from check-ins** on the card, on selected rows, or **Sync** on one row. CentHR marks each such working day Present. The first check-in of the day is the in time, the last one is the out time. A day marked Absent is amended, so the record keeps who changed it. The check-ins are linked to the attendance, so the auto attendance of a shift does not mark them again. Holidays and days in a request that waits for approval are left alone. You need the right to create attendance.

### Send reminders

- On the **Attendance & Absences** or **Pending Leave Applications** card, select **Notify all**. Next to it, **Last sent** shows when the last reminder about these employees went out.
- Or select **Notify** on a row. After a reminder, the button reads **Re-notify**; point at it to see when the last one went out.
- Or select employees with the checkboxes, then select **Notify**.

CentHR sends one email to each employee who has unmarked days, with the list of those dates. It sends one email to each approver with all the open leave applications and attendance requests of their team: the leave type, dates and days of each, with a link to it. When the email is about one employee only, that employee gets a copy. The approver is the leave approver of the document, then the line manager, then the leave approver of the department. An employee is never sent their own requests to approve. The row shows when the last reminder went out.

The message after sending names the employees CentHR could not remind: those without an email address, and those whose requests have nobody to approve them.

### Assign and change salary structures

To assign or change the structure of one employee, select **Assign structure** or **Change structure** on the row of the **Missing Salary Structure**, **Inactive Salary Structure** or **New Joiners** card. You can also do this from the employee's quick view, and select **Assign** on the **Employees** tab.

- The dialog shows the current structure, base and date, when the employee has one.
- Select the structure, the date (the first day of the cycle by default) and the base. Select **+5%** to **+25%** to raise the base; the dialog shows the change against the current base.
- CentHR submits a new Salary Structure Assignment from that date. It starts on the joining date when the employee joins later. Earlier assignments are kept, so the pay history stays as it was. The income tax slab, the payroll payable account and the variable pay come from the previous assignment.

To change many employees at once, select employees who have a structure, then select **Change structure / base**. Choose a new structure, a change of base, or both:

| Base | The new base |
|---|---|
| **Keep** | The base of each employee stays as it is |
| **Raise by %** | The base of each employee goes up by the percentage |
| **Raise by amount** | The base of each employee goes up by the amount |
| **Set to** | Every employee gets the same base |

To assign a structure to many employees who have none, select them, then select **Assign salary structure**. The bulk assignment opens with the company and the first day of the cycle filled in. After you select the structure, the employees from the audit are selected in its list. See [Salary Structure Assignments](salary-structure-assignments).

You need the right to create a Salary Structure Assignment. You cannot assign a confidential structure that you may not see.

### Delete negative draft slips

On the **Negative Salary Safeguard** card, select **Delete *n* negative drafts**. CentHR deletes the draft salary slips of the cycle with a net pay below zero. It keeps submitted slips and slips of exactly zero. Correct the cause, then generate the slips again.

An advance deduction that is larger than the salary is a usual cause. CentHR does not change the deduction. You decide how to recover the advance.

### Mark attendance automatically

**Mark auto attendance** shows when a salary structure of the company has automatic attendance. See [Payroll settings](#payroll-settings). The action marks Present on each unmarked working day of the cycle, up to today, for the employees on such a structure. It does not change holidays, leave, days in an open request, or days that have attendance. The same action runs each day by itself, and before payroll is generated. You need the right to create attendance for the company. Without a company selected, the action marks the companies that you have access to.

When the rule of the structure also has **Also mark Absent and Half Day as Present**, the action amends Absent and Half Day attendance of these employees to Present. A half day of leave and any other leave stay as they are. Amending cancels the attendance, so only a user who can cancel attendance amends it, also when payroll is generated. The daily run always does.

### Hold a salary

To withhold the salary of an employee, select **Set hold** on the row. To hold many salaries for the same reason, select the rows, then select **Hold *n***. Select how long the hold lasts: this pay cycle only, several pay cycles, or until you release it. Enter the reason. Each salary slip of the hold gets the status **Withheld**, and the normal bank entry does not pay it. An employee who is already on hold is skipped.

CentHR still makes the salary slip of a held salary, so the salary is paid when you release the hold. A draft salary slip made before the hold is saved again, so it is marked **Withheld** too, and its payroll entry marks the employee withheld, as when the hold was set before the entry. Saving recalculates the slip. If a slip cannot be saved, the message says so.

- The **On Hold** card lists the employees on hold, with the reason, the end of the hold and who set it.
- To remove a hold, select **Release** on the row. To remove many holds, select the rows, then select **Release holds**. A draft salary slip of the hold is saved again and is no longer withheld.
- To pay a withheld salary after the run, use **Release withheld salaries** on the run card. See [Run Payroll](run-payroll#pay-withheld-salaries).

## Employees

The **Employees** tab lists the employees of the cycle with their salary structure, base, the date the structure applies from, and the payroll status. Select a tile to see the active employees, the salary slips by status, or who joined or left in the cycle. **Joined this period** adds the joining date, and **Exited this period** the relieving date.

- Select **By department** to group the employees by department. Each department shows its headcount, the salary slips submitted, in draft and still to make, and a bar of its progress. Select a department to fold it away; CentHR remembers it.
- **Payable account** shows only the employees whose salaries are booked to that account: the account of their salary structure assignment, or else the default of the company.
- Search finds an employee by name, ID, department, designation, salary structure or payable account.
- Select **Assign** on the row of an active employee without a salary structure to assign one. Select employees with the checkboxes, then **Change structure / base**, to revise many. See [Assign and change salary structures](#assign-and-change-salary-structures).

## Analytics

The Analytics tab opens on **Executive breakdown**. The other views show the submitted and draft salary slips of the cycle:

| View | What it shows |
|---|---|
| **Executive breakdown** | CTC, gross pay, deductions and net pay month by month, by department and employee, for any dates |
| **By department** | The pay of each department, most costly first. **Share of cost** is the department's part of the gross pay of the cycle |
| **By salary component** | The total of each earning and deduction, and how many employees have it |
| **By employee** | The pay of each employee and their share of the net pay |
| **Multi-month comparison** | The cycle and the cycles before it. Select **3**, **6**, **12** or **24 cycles**. **Gross vs. peak** compares each cycle's gross pay with the highest of them |
| **Salary Register vs GL Reco** | The salary slips against the accrual journal entries that booked them. See below |

The department, component and employee views show four cards: the gross pay, the deductions, the net pay and the number of salary slips. Use the search box to find a department, a component or an employee.

### Executive breakdown

1. Select the first and the last date. The view starts on the dates of the cycle. Select **Reset to cycle** to go back to them.
2. Select how to group the rows: **Department → Employee**, **Department** or **Employee**. With **Department → Employee**, select a department row to show or hide its employees, or select **Expand all** or **Collapse all**.
3. Optional: select a department. The view also shows the departments under it.
4. Optional: search for an employee by ID or name.

The table has four columns for each calendar month: **CTC**, **Gross**, **Deductions** and **Net**. Each submitted salary slip that overlaps the dates counts in the month that it ends in. The cards and the total row show the rows that you see, so they follow the search.

CTC is monthly: the yearly cost to company (CTC) of the employee's salary structure assignment, or else of the employee, divided by 12. When neither has a CTC, CentHR uses the base of the salary structure assignment.

Select **Export Excel** to download the breakdown as a salary register. The file has the same rows, grouping, department and search as the screen.

### Salary Register vs GL Reco

The cards compare the debits and the credits of the salary slips with the general ledger. Select **By account**, **By journal entry** or **By employee**.

- **By employee** shows the status of each salary slip, and links to the salary slip and to its journal entry. When payroll books each employee separately (**Book payroll per employee** in [Payroll settings](#payroll-settings)), the view also compares the earnings and the deductions of each slip with the journal lines that name the employee. HRMS names the employee only on party accounts, so an earning that is booked to an expense account is not compared. Such a cell shows **—**.
- Use the search box to find an account, a journal entry, a payroll entry or an employee.
- Select **Export (Excel)** to download the rows that you see.
- Select **Open report** to open the **Salary Register vs GL** report in Desk. The report does the same reconciliation for any dates, and has filters for the view, the status, the department and the employee.

The view's name shows the number of accounts with a variance and salary slips without a journal entry, after you open it once.

## Advances & Deductions

This tab has two lists, one tab each: the advances that are not yet recovered, and the deductions that payroll takes in this cycle. Use the search box of a list to find an employee, an advance or a salary component. Select a column heading to sort the list by that column. Select it again to reverse the order.

The cards at the top show the number of pending advances, the amount not yet recovered, the advances that are due and not yet scheduled, and the total of the deductions of the cycle.

### Auto-recovery

The **Auto-recovery on** or **off** label shows if auto-recovery is active for the company. When it is active, CentHR deducts overdue advances from the salary when you generate payroll. Select the label to change it. You must select a company first.

### Pending employee advances

This list shows paid advances that the employee has not settled by a claim or a return.

| Column | Meaning |
|---|---|
| **Due** | The status in the table below, and the date by which the employee must settle the advance |
| **Recovered** | The amount settled so far by expense claims, returns and salary deductions, of the amount paid |
| **Unrecovered** | The amount that is still to recover |
| **Scheduled** | The part that a salary deduction takes when payroll runs |

| Status | Meaning |
|---|---|
| **Overdue** | The due date is before this cycle |
| **Due this cycle** | The due date is in this cycle |
| **Upcoming** | The due date is after this cycle |
| **No due date** | The advance has no due date. Payroll treats it as due from its posting date |

To recover an advance from salary:

1. Select **Recover** on the row of the advance.
2. Select the deduction component.
3. Change the amount to recover only a part. The rest stays on the advance, and you can recover it in a later cycle.
4. Select **Add deduction**.

CentHR submits an additional salary deduction. The salary slip of the cycle reduces the net pay by that amount, and HRMS records it as a return on the advance.

To recover every advance that is due, select **Recover all due**. You must select a company first. CentHR skips an advance when an expense claim against it is still in approval.

Select **View**, or the row, to see the quick view of an advance. It shows:

- If the advance is overdue, due in this cycle or upcoming.
- Why payroll recovers it, or does not recover it, in this cycle.
- The expense claims and salary deductions that settled it, with the salary slip of each deduction.

### Deductions this cycle

This list shows the additional salary deductions that payroll takes in this cycle.

| Type | Meaning |
|---|---|
| **Advance recovery** | A deduction that recovers an employee advance |
| **One-time** | A deduction with a payroll date in this cycle |
| **Recurring** | A deduction that repeats in every cycle of its period. The **Payroll date** column shows the period |

The **Salary slip** column shows the salary slip of this cycle that carries the deduction. It shows **Not on a slip yet** until you generate payroll.

To add a deduction:

1. Select **Add deduction**.
2. Select the employee and the deduction component, and enter the amount.
3. For a single deduction, select the payroll date. For a deduction in every cycle, select **Deduct in every cycle of a period** and the first and the last date.
4. Select **Add deduction**.

The employee must have a salary structure. You need permission to create Additional Salary records.

Select a row to see the deduction. A deduction that recovers an advance opens that advance.

On the **Payroll Processing** tab, the **IOU deduction** column shows what each salary slip deducts to recover advances.

## Reports

The Reports tab groups the reports in Payroll, Attendance, Leaves, HR & Staff, Advances and Other, always in this order. It shows only the reports that you have permission to open. A report opens in Desk.

- Search finds a report by its name, its document type, its module or its type.
- Select the star of a report to add it to your favourites. Your favourites show first in their group, in the **Favourites** card and in the **Pinned** line above the groups. Select the star on a pinned report to remove it. Favourites are kept in your browser.
- When no report matches, select **Reset filters** to clear the search and the category.

A new custom report shows by itself when it reports on an HR or payroll document, or belongs to an HR, payroll or CentHR module.

## Payroll settings

Select **Payroll settings** at the top of the dashboard. You must select a company first. An HR Manager, a System Manager or a role that can change the HRMS Payroll Settings can change the settings.

| Setting | Applies to | Meaning |
|---|---|---|
| **Cycle starts on day** | The company | Day 1 to 28. The dialog shows the day the cycle ends, the dates of the cycle selected on the dashboard with the day that you enter, and the dates of the next cycle. CentHR runs monthly cycles only |
| **Recover overdue advances in payroll** | The company | When you generate payroll, overdue advances are deducted from the salary of that cycle |
| **Working days are counted from** | All companies | Leave or Attendance |
| **A day without attendance counts as** | All companies | Present or Absent. Used when working days are counted from attendance |
| **Count holidays as working days** | All companies | Holidays are part of the days that a salary is spread over |
| **Book payroll per employee** | All companies | The accrual journal names each employee on the payroll payable line |

The last four settings are the Payroll Settings of HRMS. A change applies to every company of the site.

### Who can submit salary slips

In **Payroll settings**, go to **Who can submit salary slips** and select the roles. Only users with one of these roles can submit salary slips: on the dashboard, in a payroll run and in Desk. A System Manager always can. The **Submit** buttons do not show for other users.

Leave the list empty to let the standard Salary Slip permissions decide. The list applies to every company. It is kept in **CentHr Settings > Payroll**, so only a System Manager can change it.

### Confidential batches and auto-attendance

In **Payroll settings**, go to **Confidential batches and auto-attendance** and select **Set up rules**. Add one rule for each salary structure that needs one.

| Field | Meaning |
|---|---|
| **Confidential** | The employees on the structure are paid in their own payroll batch. Only users with one of the roles see these employees, their salary slips and their amounts |
| **Roles that may see them** | One or more roles for a confidential structure. A user with any of them sees the employees. A System Manager always sees them |
| **Payroll batch** | The name of the batch, for example Confidential or Expat |
| **Mark attendance automatically** | Unmarked working days of these employees become Present |
| **Also mark Absent and Half Day as Present** | Absent and Half Day attendance of these employees is amended to Present too. Leave is never changed |

A user without one of the roles does not see the employees of a confidential structure on any tab, in the totals, in lists or in reports. Employees still see their own salary slips.


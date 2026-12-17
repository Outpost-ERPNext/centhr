# CentHR PMS Guide

Follow the steps in order. They take one employee, **Beta One**, through a full quarter: KPIs, 360 review, overall score and increment. The figures are those of the HR sheet (June, July, August), entered here as July, August and September.

Every step says what you must see. If you see something else, note the step number.

A full recording of this flow, for Q2 2025-2026 (Apr, May, Jun), is in `docs/video/pms-test.mp4` (about 10 minutes). Every step in it is clicked in the app.

## Before you start

- On any site other than `centhr16.localhost`, first do "Set up another site" below.
- Open `<your site>/centhr/login`. Here that is `http://centhr16.localhost:8003/centhr/login`.
- The password is the one you set for each user. On `centhr16.localhost` it is the default one in `pms_test_companies.py`, in the `frappe-bench-16` folder.
- Use **Fiscal year 2025-2026** and **Q3** everywhere. CentHR fills in 2026-2027 and Q4 by itself on some pages, so change both. Q3 2025-2026 has no test records yet.
- The PMS pages are in the left menu, under **Performance > PMS**.

| Login | Who | Used in |
|---|---|---|
| `superhr@pms.test` | Super HR, every company | Step 1 |
| `hr.beta@pms.test` | HR of Beta Test Co | Steps 1 to 5, 7, 8, 10, 11 |
| `lm.beta@pms.test` | Line manager of Beta One | Steps 6, 9 |
| `two.beta@pms.test` | Peer of Beta One | Step 9 |
| `one.beta@pms.test` | Beta One, the employee | Steps 6, 10 |
| `hr.outpost@pms.test` | HR of Outpost | Step 1 |

## Set up another site

The logins, the company and the fiscal year are data. They do not come with the code, so create them once on each site. Use a test site, never a live one.

Everything here is done on the screen. Do it once, in this order, logged in as the **Administrator** (or a user with the role System Manager). The site must already run the latest CentHR code, because the update adds the roles Super HR, PMS User and PMS Line Manager.

- **Desk** means `<your site>/desk`.
- **CentHR** means `<your site>/centhr`.

### A. Create the fiscal year and the company

1. In the desk, search for **Fiscal Year** and choose **Add Fiscal Year**. Enter Year Name `2025-2026`, start 01-04-2025, end 31-03-2026. Save.
2. In the desk, search for **Company** and choose **Add Company**. Enter Company `Beta Test Co`, Abbr `BTC`, your currency and your country. Save.
   - **You must see:** the company has a Default Payroll Payable Account and a Cost Center. CentHR needs both in part D.
3. You also need a second company, for the second HR user. This guide calls it **Outpost**. Any company that exists on your site will do.

### B. Create the six users

| Email | First name | Last name | Roles to tick |
|---|---|---|---|
| `superhr@pms.test` | Test | SuperHR | Super HR, HR Manager, HR User, PMS User, PMS Line Manager |
| `hr.beta@pms.test` | Beta | HR | Employee, HR Manager, HR User |
| `lm.beta@pms.test` | Beta | LM | Employee, PMS User, PMS Line Manager |
| `one.beta@pms.test` | Beta | One | Employee, PMS User |
| `two.beta@pms.test` | Beta | Two | Employee, PMS User |
| `hr.outpost@pms.test` | Outpost | HR | Employee, HR Manager, HR User |

Do these steps for each user:

1. In the desk, search for **User** and choose **Add User**. If a small window opens, choose **Edit Full Form**.
2. On the tab **User Details**, enter the Email, First Name and Last Name. Untick **Send Welcome Email**. Save.
3. Open the tab **Roles & Permissions**. Tick the roles of the table. The list of roles shows only after the first save.
4. Open the tab **Settings**, then **Change Password**. Enter a password in **Set New Password**. Save.
   - **You must see:** User Type is **System User**.

Do not give any of these users the role System Manager. A System Manager sees every company, so the company lock would not show.

### C. Create the lists that the employee form needs

The employee form does not save without these. Create one of each for Beta Test Co. Then create the Channel, Department, Holiday List and Salary Structure again for Outpost, or use the ones it has.

| In CentHR, open | Choose | Enter |
|---|---|---|
| Org Master > Department | New department | `Beta People`, company Beta Test Co. Then a second one, `Beta Sales` |
| Org Master > Grade | New grade | `Senior Level`, `Medium Level` and `Junior Level`, if they are missing |
| Org Master > Designation | New designation | `HR Manager`, `Manager` and `Analyst`, if they are missing |
| Org Master > Employment Type | New employment type | `Full-time`, if it is missing |
| Org Master > Channel | New channel | `Beta Test Channel`, company Beta Test Co |
| Org Master > Salary Structure | New structure | `Beta Test Structure`, company Beta Test Co, your currency. Save, then submit |
| Holiday List | New holiday list | `Beta Holidays 2025-2026`, 01-04-2025 to 31-03-2026, company Beta Test Co |
| Shift | New shift | `Beta Day Shift`, 09:00 to 18:00 |

### D. Create the five employees

Create them in this order. Beta LM must exist before Beta One and Beta Two.

| Employee | User ID | Company | Department | Designation | Grade | Reports to |
|---|---|---|---|---|---|---|
| Beta HR | `hr.beta@pms.test` | Beta Test Co | Beta People | HR Manager | Senior Level | Tick **No Line Manager** |
| Beta LM | `lm.beta@pms.test` | Beta Test Co | Beta Sales | Manager | Medium Level | Tick **No Line Manager** |
| Beta One | `one.beta@pms.test` | Beta Test Co | Beta Sales | Analyst | Junior Level | Beta LM |
| Beta Two | `two.beta@pms.test` | Beta Test Co | Beta Sales | Analyst | Junior Level | Beta LM |
| Outpost HR | `hr.outpost@pms.test` | Outpost | Human Resources | HR Manager | Senior Level | Tick **No Line Manager** |

In CentHR, open **Employees** and choose **New employee**. Fill in the tabs:

1. **Overview:** the name, and the values of the table. Also enter:
   - Gender, Date of Birth, and Date of Joining 01-01-2025
   - Employment Type `Full-time`, Cost Center `Main - BTC`, Channel `Beta Test Channel`
   - Leave **Create User Automatically** unticked. The user exists already.
2. **Address & Contacts:** Company Email, the same as the User ID.
3. **Attendance & Leaves:** Holiday List and Default Shift, from part C.
4. **Salary:** Salary Structure from part C, Employee Base `1`, From Date 01-04-2025.
5. **Personal Details:** Marital Status.
6. **Connections:** Payroll Payable Account `Payroll Payable - BTC`.
7. Save.

For Outpost HR, use the cost center, channel, holiday list, salary structure and payable account of Outpost.

- **User ID** is the important field. It gives an HR user their company. Without it, they see no company.
- `superhr@pms.test` gets **no** employee record. The role Super HR opens every company.

### E. Set up PMS

Log out, then log in to CentHR as `hr.beta@pms.test`. This also tests the new login.

1. Open **PMS Settings** and choose **New settings**. Company is already Beta Test Co. Enter Overall KPI Weight `70` and Overall 360 Weight `30`. Then add these rows and save:

   | Table | Rows |
   |---|---|
   | KPI Score | `0-59` Needs Improvement, `60-74` Average, `75-89` Good, `90-100` Excellent |
   | Overall Score | `0-39` Poor, `40-69` Average, `70-89` Good, `90-100` Excellent |
   | Increments | `0-39` Fire, `40-69` PIP, `70-100` Increment with Increment % `10` |

2. Open **KPI UOM**, choose **New unit** and create `Count`, if it is missing.
3. Open **PMS Question Bank** and choose **New question**. Create at least two questions, with Question Head `Non KPI` and **Is a General Question** ticked. For example:
   - Works well with the team and shares knowledge.
   - Communicates clearly and on time.
4. Open **PMS Employee Relationship** and choose **Run peer mapping**.
   - **You must see:** Beta One has line manager Beta LM and peer Beta Two.

The site is ready. Go on with Step 1.

## Flowchart

```mermaid
flowchart TD
    subgraph SETUP["Set up once for each company"]
        A["HR: PMS Settings<br/>KPI 70% + 360 30%, score ranges"] --> B["Peer mapping<br/>line manager + up to 2 peers"]
    end

    subgraph MONTH["Every month: KPIs"]
        C["HR: KPI Template, draft<br/>KPIs, targets, weights"] --> D{"Weights = 100 and<br/>targets above 0?"}
        D -- No --> C
        D -- Yes --> E["HR submits the template"]
        E --> F["CentHR creates the KPI Result"]
        F --> G["Line manager enters the<br/>achieved values and submits"]
        G --> H["KPI score of the month"]
    end

    subgraph QUARTER["Every quarter: 360 review"]
        I["HR: Weight & 360° Assignment<br/>line manager 60 + peers 40"] --> J["HR: Create PMS Form"]
        J --> K{"Submitted KPI Result<br/>in the quarter?"}
        K -- No --> L["Employee is skipped"]
        K -- Yes --> M["HR: close the questionnaire"]
        M --> N["Line manager and peers<br/>rate the questions 1 to 5"]
        N --> O["360 score"]
    end

    subgraph RESULT["Outcome"]
        P["Overall score<br/>KPI x 70% + 360 x 30%"] --> Q["HR generates the Score Sheet"]
        Q --> R{"HR decides"}
        R -- Approve --> S["Increment is final"]
        R -- Reject --> T["Sheet is rejected"]
    end

    B --> C
    H --> I
    H --> P
    O --> P
```

## Check the set-up

### Step 1: Each HR sees only their own company, and it is set for them

1. Log in as `hr.beta@pms.test` and open **Employees**.
   - **You must see:** only Beta Test Co employees. The Company filter shows Beta Test Co and cannot be changed.
2. Open **Weight & 360° Assignment** and choose **New 360 review**.
   - **You must see:** Company is already **Beta Test Co** and is greyed out. The Fiscal Year list opens.
   - The same holds on every form and list that has a Company field, in PMS, payroll, leave and attendance.
3. Log out. Log in as `hr.outpost@pms.test` and open **Employees**.
   - **You must see:** only Outpost employees, and Company set to Outpost.
4. Log out. Log in as `superhr@pms.test` and open **Employees**.
   - **You must see:** the employees of both companies.
5. As `superhr@pms.test`, open **New 360 review**.
   - **You must see:** Company is free to choose (Beta Test Co and Outpost), and the Fiscal Year list opens.

### Step 2: Check the PMS Settings

1. Log in as `hr.beta@pms.test`.
2. Open **PMS Settings > Beta Test Co**.
   - **You must see:** KPI weight 70, 360 weight 30, and the score ranges filled in.

### Step 3: Check the line manager and the peers

1. Open **PMS Employee Relationship > Beta One**.
   - **You must see:** line manager Beta LM, peer Beta Two.

## KPIs, every month

### Step 4: A wrong KPI Template is refused

1. Still as `hr.beta@pms.test`, open **KPI Template** and choose **New template**.
2. Choose fiscal year 2025-2026, month **Jul**, employee **Beta One**.
3. Add one KPI: Complaints, UOM Count, target 100, polarity Negative. The weight starts at 100: change it to 70.
4. Save, then submit.
   - **You must see:** "The weights of the KPIs must add up to 100. They add up to 70.0."

Keep this draft open for step 5.

### Step 5: Submit the three KPI Templates

1. Add the second July KPI from the table to the draft. Save, then submit.
2. Make and submit a new template for August, and one for September. Use UOM Count for every KPI.

| Month | KPI | Target | Weight | Polarity |
|---|---|---|---|---|
| Jul | Complaints | 100 | 70 | Negative |
| Jul | Sales calls | 95 | 30 | Positive |
| Aug | Response time | 200 | 20 | Negative |
| Aug | Rework | 60 | 80 | Negative |
| Sep | Units sold | 500 | 50 | Positive |
| Sep | New clients | 10 | 50 | Positive |

- **You must see:** each template is Submitted, and **KPI Result** has a new draft for each month.

*Negative* means that a lower value is better.

### Step 6: The line manager fills in the KPI Results

1. Log out. Log in as `lm.beta@pms.test` and open **Notifications**.
   - **You must see:** three notices that a KPI Result of Beta One is ready to fill in. A click opens the result.
2. In each KPI Result enter the **Achieved** values. Save, then submit.

| Month | Achieved | KPI scores | Month score | Remark |
|---|---|---|---|---|
| Jul | Complaints 120, Sales calls 45 | 58.33 + 14.21 | **72.54** | Average |
| Aug | Response time 150, Rework 70 | 20 + 68.57 | **88.57** | Good |
| Sep | Units sold 400, New clients 5 | 40 + 25 | **65.00** | Average |

- **You must see:** the month scores and remarks of the table.
- Response time works out to 26.67, but a KPI earns at most its weight. So it gets 20.

3. Log out. Log in as `one.beta@pms.test` and open **Notifications**.
   - **You must see:** a notice for each submitted KPI Result.

## 360 review, every quarter

### Step 7: Set up the 360 review

1. Log out. Log in as `hr.beta@pms.test`.
2. Open **Weight & 360° Assignment** and choose **New 360 review**.
3. Company is already Beta Test Co. Every department of the company is listed, with 60 and 40. Choose 2025-2026 and **Q3**.
4. In any row, change the line manager weight to 70%. The peer weight becomes 30%. Set it back to 60%. Save.
5. On the row of **Beta Sales - BTC**, choose **Submit** and confirm. **Submit All** does this for every department.
   - **You must see:** the row shows **Submitted** and its weights are locked. Only employees of submitted departments get a questionnaire.

### Step 8: Create and send the questionnaire

1. Open **Create PMS Form**. Choose 2025-2026, Q3. Company is already set.
2. Tick exactly **two** questions.
3. Choose **Check who gets them**.
   - **You must see:** 1 new questionnaire and 2 employees skipped. Beta LM and Beta Two have no submitted KPI Result in Q3.
4. Choose **Create questionnaires** and confirm.
5. Open **Form Dashboard** and choose Q3. On the row of Beta One, choose **Close**, then **Close and send**.
   - **You must see:** "1 questionnaire closed". A questionnaire without questions has no Close button.

### Step 9: The line manager and the peer give their review

1. Log out. Log in as `lm.beta@pms.test`. Open the new notice, or open **My Reviews**.
2. Give the first question **3 stars** and the second **4 stars**. Choose **Submit Feedback** and confirm.
3. Log out. Do the same as `two.beta@pms.test`.
   - **You must see:** each review is submitted.

3 and 4 stars make an average of 3.5, as in the sheet.

## Outcome

### Step 10: Check the overall score

1. Log out. Log in as `one.beta@pms.test` and open **Notifications**.
   - **You must see:** "Your performance review of Q3 2025-2026 is complete".
2. Log out. Log in as `hr.beta@pms.test` and open **Overall Score Dashboard**. Choose the Quarterly view and Q3.
   - **You must see** these figures for Beta One:

| Score | How | Result |
|---|---|---|
| KPI score | (72.54 + 88.57 + 65.00) / 3 | **75.37** |
| 360 score | 3.5 / 5 x 60 = 42, plus 3.5 / 5 x 40 = 28 | **70.00** |
| Overall score | 75.37 x 70% + 70 x 30% | **73.76** |
| Remark | range 70 to 89 | **Good** |

### Step 11: Approve the Score Sheet

1. Open **Score Sheets**. Choose 2025-2026, Q3. Choose **Generate**.
   - **You must see:** one pending sheet, for Beta One: score 73.76, Increment 10%.
   - Beta One has no salary (CTC) on their employee record, so there is no real new CTC to check.
2. Tick the sheet, choose **Approve 1** and confirm.
   - **You must see:** status Approved.
3. Open the July **KPI Result** of Beta One and try to cancel it.
   - **You must see:** it is refused, because the Score Sheet uses this score.

## Extra checks

### Step 12: Send a reminder by hand

1. As `hr.beta@pms.test`, open **PMS Settings > Beta Test Co** and choose **Send a notice**.
2. Choose **KPI Results missing**, 2025-2026, Q3, and send it.
   - **You must see:** "Sent to ..." with the number of people, and a notice that lists the employees without a KPI Result.

### Step 13: A new mapping fills itself in

1. Open **PMS Employee Relationship** and choose **New mapping**.
2. Choose the employee Beta One. Do not save.
   - **You must see:** line manager Beta LM and peer Beta Two are filled in.

## What this test cannot show

- **Emails:** they go out only after an outgoing email account is set up. Until then, notices appear only in CentHR.
- **HRBP notices:** they go out only after HRBPs are added for each channel in PMS Settings.
- **Reminders by date:** CentHR sends these itself on days 2 to 16 of the month. Step 12 sends one by hand.

## To test again

Each employee can have only one KPI Template for each month, so each run needs a new quarter. In 2025-2026, Q2 holds the recording, and Q1, Q3 and Q4 are free. In 2026-2027, Beta One has records in every quarter.

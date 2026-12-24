# Employee Guide

How to add an employee and manage everything on their profile page, in plain English.

> Covers the **web app**. Written from the app's code on 15 Dec 2026 and not yet checked by clicking through every screen. Report anything that differs. Settings screens are explained in the [Settings Guide](SETTINGS_GUIDE.md).

## Contents

- [Four rules that apply everywhere](#four-rules-that-apply-everywhere)
- [Before you add anyone](#before-you-add-anyone)
- [Adding a new employee](#adding-a-new-employee)
- [The page header](#the-page-header)
- [The tabs](#the-tabs)
- [Deactivate, Terminate, Rehire](#deactivate-terminate-rehire)
- [Messages you may see](#messages-you-may-see)

## Four rules that apply everywhere

1. **Employment comes first.** A person's *personal details* are who they are. Their *employment* is their period of work for a company: a company, a joining date and a pay basis. Assignment, compensation, salary, bank and statutory records can only exist **inside** an employment period. No employment, no work records.
2. **Changes are dated, and old ones are kept.** Assignment, Compensation, Statutory and Banking never overwrite. Each change adds a new row that starts on an *effective date*. The old rows stay in the history list below. Two rows can't cover the same date, and the date must fall inside the employment period.
3. **Some tabs carry values forward and some don't.** In **Assignment**, a field you leave blank keeps its current value. In **Compensation** and **Statutory**, every field must be filled in again on each change.
4. **A missing button means your role doesn't allow it.** Ask your Company Administrator if you need access.

## Before you add anyone

Set these up first in Settings. Without them the forms have nothing to pick from.

| You need | Why | Guide |
|---|---|---|
| A legal entity (company) | Every employment belongs to one | [Legal Entities](SETTINGS_GUIDE.md#companies) |
| A branch, a department and a designation | Required for the first assignment | [Branches](SETTINGS_GUIDE.md#branches), [Departments](SETTINGS_GUIDE.md#departments), [Designations](SETTINGS_GUIDE.md#designations) |
| A shift | Only if you assign shifts | [Shifts](SETTINGS_GUIDE.md#shifts) |
| A grade | Optional | [Grades](SETTINGS_GUIDE.md#grades) |
| A salary structure | Only to pay a monthly-salaried employee by structure | [Salary Structures](SETTINGS_GUIDE.md#salary-structures) |

## Adding a new employee

**Employees → Add Employee.** Only the **first name** is required. Everything else can be added later from the employee's page. An employee code is generated for you.

The form has these sections: Personal details, Personal contact, Address, Emergency contact, **Job**, Compensation, Bank details, Statutory details, Previous employment, Education, Nominees and family, Documents.

**The Job section matters most.** Filling in *Company* and *Joining date* creates the employment record. You **must** fill them in if you also enter any branch, department, designation, pay, bank or statutory detail, because all of those start on the joining date. If you leave Job empty, you get a person with no employment and must add it later (see [Employment](#employment)).

After you save, the app opens the new employee's page. If some sections failed to save, a message lists what to add from their page.

**Recommended order for a complete setup**

1. Add Employee (with the Job section filled in).
2. [Employment](#employment): check company, joining date, pay basis.
3. [Assignment](#assignment): branch, department, designation, manager, shift.
4. [Compensation](#compensation) and [Salary](#salary).
5. [Statutory](#statutory) and [Banking](#banking).
6. [Identity](#identity) and [Documents](#documents).
7. Header menu → **Invite to log in**, so they can use the app themselves.

## The page header

Shows the photo or initials, name, status, designation, department, branch, who they report to, shift, joining date and time with the company. Buttons:

| Button | What it does |
|---|---|
| **Edit** | Opens the **personal details** form: name, date of birth, gender, marital status, blood group, nationality, father's/husband's name, personal email and mobile, address, emergency contact. It does not edit work or pay. |
| **Confirm** | Shown only while the employee is on **Probation**. Moves them to **Active**. **This cannot be undone.** |
| **⋯ → Invite to log in** | Emails a login invitation. Needs a **personal email** on the profile. Fails if they already have a login. |
| **⋯ → Deactivate** | Takes away their access, now or from a date. See [Deactivate, Terminate, Rehire](#deactivate-terminate-rehire). |
| **⋯ → Cancel scheduled deactivation** | Shown only when a future deactivation is set. |
| **⋯ → Reactivate** | Shown for a deactivated employee. Makes them active again. |

## The tabs

On a wide screen the tabs are in a side menu in three groups: **Profile**, **Work**, **Pay**. On a narrow screen they become a strip across the top.

### Overview

A summary of the whole profile. **Work and role** shows designation, department, reporting manager, branch, work location, shift, company, joining date, probation end and pay basis. Hover a field and click the pencil to change it. **Personal details** lists what is filled in and names what is missing. **More to edit** jumps to the other tabs. On the right: leave balances and documents.

- **Change assignment / Change shift** open the assignment change form.
- **Both stay greyed out, with a warning, until the employee has an employment record.** Click **Add employment** in the warning to go to the Employment tab.

### Identity
*Profile group.* PAN, Aadhaar, UAN and father's/husband's name. These are sensitive and shown only to people allowed to see them. Click edit, change what you need, save.

### Experience, Education, Dependents
*Profile group.* Three simple lists. Add, edit or delete rows.

| Tab | Required to add a row | Also records |
|---|---|---|
| Experience | Company name, From date | Designation, To date, last CTC, reason for leaving, prior PF membership, previous UAN, PF account and ESI numbers |
| Education | Qualification | Institution, year of passing |
| Dependents | Full name, Relationship | Date of birth, gender, guardian (for a minor), Aadhaar, whether a **PF nominee** or **gratuity nominee** (with share %), whether an **ESI dependent** |

### Documents
*Profile group.* Files for this employee. Documents collected during onboarding appear here automatically once the onboarding case is activated.

- **Upload:** choose a *Document type* (Photo, PAN card, Aadhaar card, Address proof, Education certificate, Previous employment proof, Bank proof, Other) and a file, then **Upload**.
- Each document shows a status: pending, **Verified** or **Rejected**.
- **Verify** marks it checked. **Reject** requires a written reason, which is shown on the document. **Delete** removes it.

### Employment
*Work group.* The period of work. This is where a person with no employment gets one.

- **Create first employment**: company, joining date (both required), pay basis, probation end date (optional).
- **Pay basis** decides which days off are paid: *Monthly salaried* pays holidays and weekly offs. *Daily wage* pays public holidays only.
- **Probation end date** only matters for leave: policies that don't accrue during probation earn nothing up to this date. Confirming the employee fills it in if it is empty.
- **Edit employment** can correct the **company, probation end date and pay basis**. It cannot change the joining date.
- **Terminate** ends the employment. **Rehire** starts a new one. See below.
- The history list shows every past employment.

### Assignment
*Work group.* Where the employee sits and when they work. **Prerequisite: an employment period covering the effective date.**

Each change needs an **effective date** and a **change type**:

| Change type | Use for | Needs |
|---|---|---|
| Initial | First placement | Branch, department and designation are all required |
| Transfer | Branch, department or location move | Permission to transfer |
| Promotion | New designation or grade | Permission to promote |
| Manager change | New reporting manager | Permission to transfer |
| Shift change | New shift (pick **No shift** to remove one) | A shift must be chosen |

Other fields: grade, reporting manager, dotted-line manager, cost centre, work location (Office, Work from home, Hybrid, Field) and a reason. **Leave a field blank to keep its current value.**

Changing the **reporting manager** first checks whether leave or approval requests are pending for the old manager. If there are, you see the numbers and must confirm. You cannot make yourself someone's manager.

### Compensation
*Pay group.* The history of the employee's **annual CTC** (cost to company). To record one you need an **effective date, revision type** (Joining, Annual, Promotion, Correction, Market), **annual CTC, currency and a reason**. All are required every time. The first one should be the joining CTC.

### Salary
*Pay group.* How that CTC is paid out. Compensation is *how much*. Salary is *in what pieces*.

- **Monthly salaried:** a **salary structure** (a template of pay lines) is applied to the CTC and the breakup is shown. **Edit salary** changes the CTC, the structure or a pay line together. The editor can also save your changes as a new structure that every employee can use.
- **Daily wage:** **Assign salary** → *Daily rate*, plus an effective date and a reason.
- **Salary as of** lets you view the breakup on any past or future date.
- **Prerequisite:** a salary structure must already exist (Settings → Salary Structures). The salary tab is for people who manage payroll.

### Statutory
*Pay group.* Provident fund, ESI, labour welfare fund, professional tax and **tax regime**. Every field is required on each change, with a **reason**. **The tax regime can be switched only once per financial year.** Needs an employment period covering the date.

### Banking
*Pay group.* Where salary is paid: effective date and **payment mode** are required. Account holder, account number, bank name, IFSC and bank branch are optional. **After saving, only the last 4 digits of the account number are shown.** Bank details stay on file after termination.

### Attendance
*Work group.* Day-by-day attendance for a date range. Use the quick range buttons or set **From** and **To**.

- **Record punch** adds a punch for the employee.
- **Mark attendance** marks a whole day for someone else. It is not shown on your own profile.
- **Calculate today** recalculates today's attendance.
- People allowed to manage it also see the employee's **face enrollment** here.

## Deactivate, Terminate, Rehire

These are different, and people confuse them.

| | Deactivate | Terminate |
|---|---|---|
| Where | Header **⋯** menu | **Employment** tab |
| What it does | Switches off their **access to the app**, now or from a date you choose | **Ends their employment** on a last working day |
| Undo | **Reactivate** any time | **Cannot be undone.** Instead, **Rehire** starts a *new* employment |
| History | Nothing is lost | Identity and all history are kept |

Use *Deactivate* to lock someone out. Use *Terminate* when they have left the company. Rehire is offered once the previous employment has ended, and starts a new period with a new joining date.

## Messages you may see

| Message | What it means and what to do |
|---|---|
| No active employment episode covering this date | The date is outside the employee's employment. Add employment first, or choose a date on or after the joining date. |
| This effective date overlaps an existing row | A record already covers that date. Pick another date. |
| This record was changed by someone else | Someone saved first. Reload to see the latest, then redo your change. |
| This employee already has an active employment episode | They are already employed. Edit that one, or terminate it before rehiring. |
| Add a personal email to their profile first | Needed to send an invitation. Use **Edit**. |
| This employee already has a login account | The invitation isn't needed. |
| Tax regime can only be switched once per financial year | Wait for the next financial year. |
| Your plan's employee seat limit has been reached | The company has no free employee seats. |
| No active salary structure exists yet | Create one in Settings → Salary Structures, then assign. |
| You don't have permission to do that | Your role doesn't allow it. Ask your Company Administrator. |

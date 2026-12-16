# Manual test record — all implementation stages

Run these checks in a browser after installing requirements and starting the server.
Record each result as Pass/Fail and add a screenshot to your project submission where useful.

| ID | Steps | Expected result | Result |
|---|---|---|---|
| MT-01 | Open `/register`; register with a new email, display name, and valid matching password | Account is created; browser opens dashboard | Not run in build environment |
| MT-02 | Try registering the same email again | Registration is rejected with duplicate-email message | Not run in build environment |
| MT-03 | Register with a password shorter than 8 characters or missing a digit | Validation message appears; account is not created | Not run in build environment |
| MT-04 | Log in using correct credentials | Dashboard opens and greets the user | Not run in build environment |
| MT-05 | Log in with unknown email, then with wrong password for a known email | Both attempts show `Invalid email or password.` | Not run in build environment |
| MT-06 | Change display name from Profile | Updated name appears on the next dashboard view | Not run in build environment |
| MT-07 | Change password using an incorrect current password | Password is not changed; user remains logged in | Not run in build environment |
| MT-08 | Change password using correct current password, log out, log in with new password | New password works; old password fails | Not run in build environment |
| MT-09 | Stop and restart the process, then log in | Account still exists in SQLite | Not run in build environment |

Automated checks in `tests/` have been executed in the build environment.


## Stage 3 — appointments and tasks

1. Log in as User A and open **Appointments**. Create an appointment with a title, start and end date-time, and optional location/notes. Confirm it appears in chronological order.
2. Submit an appointment whose end is earlier than its start. Confirm the error reads **End time must be after start time** and no record is created.
3. Create two appointments on different dates. Filter by a date range and confirm only appointments whose start date falls in the inclusive range are displayed.
4. Create an appointment from 10:00 to 11:00, then create another appointment from 10:30 to 11:30. Confirm a conflict warning appears and the second appointment is not saved until **Save anyway** is selected. Confirm cancelling returns to the form without saving.
5. Create a task due at 10:30 while an appointment runs from 10:00 to 11:00. Confirm the conflict warning and verify the task is not saved until explicitly overridden.
6. Create a task with priority **High** and status **Not Started**. Change its status to **Completed** and verify it is visually struck through/distinguished. Reopen it and verify the status changes back.
7. Filter tasks by **High** priority, then combine status and due-date filters. Confirm only matching tasks remain.
8. Use Delete on an appointment and a task. Cancel one confirmation and confirm no change; confirm the other and verify the record is permanently removed.
9. Register User B in a separate browser session. Create a private appointment and task under User B. Log in as User A and verify neither item is visible, editable, nor deletable.
10. Restart the app and sign back in. Confirm appointment and task records remain.

## Browser/time-zone note

The appointment and task forms submit the browser's current UTC offset with each `datetime-local` value. Test on the same device/time zone used to run the local application.

## Stage 4 — goals and progress (FR-13 / FR-14)

1. Create a goal with a numeric target of 100; verify it is created with status Active and 0% progress.
2. Record progress of 50; verify the displayed percentage is 50% and a progress-history entry is added.
3. Record enough progress to reach 100%; verify the goal enters Pending Completion and asks for confirmation.
4. Choose **Keep active**; verify it returns to Active. Record progress to 100% again and choose **Confirm completion**; verify status Completed.
5. Delete a goal with history after accepting the confirmation; verify the goal and all progress history are removed.
6. Try a progress value that is negative, non-numeric or exceeds the target; verify it is rejected and not stored.

## Stage 5 — events and reminders (FR-15 / FR-16)

1. Create an event with title, date/time, location and description; verify it appears in chronological order.
2. Create an event with no reminder, then events with 5-minute, 1-hour and 1-day reminder offsets; verify the selected single offset is shown.
3. Edit an event date/time and reminder offset; verify its old scheduled reminder is cancelled and exactly one replacement is scheduled.
4. Remove the reminder by editing the event and selecting **No notification**; verify the previous scheduled reminder is cancelled.
5. Delete an event after confirming; verify the event and its reminder are removed/cancelled.
6. Allow a reminder time to pass while the application process is running; verify a local/in-app reminder is shown once and can be dismissed/read.

## Stage 6 — budgets and expenses (FR-17 through FR-21)

1. Open **Finance → Budgets**. Create a budget for 1–31 December 2026, all categories, EGP 1,000 and threshold 80%. Verify it appears with 0 spent, EGP 1,000 remaining and 0% usage.
2. Try creating the same period and category again. Verify the duplicate is rejected. Create a Food budget for the same period to confirm different categories are allowed.
3. Try an amount of `-50` (AT-17). Verify the error **Budget must be > 0** appears and no budget is stored. Also try zero and an alert threshold outside 1–100.
4. Record an expense of EGP 50 for Food on 15 December (AT-18). Verify the expense is saved and the applicable budget total changes to EGP 50.
5. Edit that expense from EGP 50 to EGP 80 (AT-19). Verify the amount and every affected budget status are recalculated. Delete the expense and verify totals are recalculated again.
6. With a budget of EGP 1,000 and recorded expenses totaling EGP 400, open **Budget Status** (AT-20). Verify total spent = EGP 400, remaining = EGP 600 and usage = 40%.
7. Test threshold alert: for an EGP 1,000 budget with 80% threshold, record expenses totaling EGP 800. Verify one Threshold alert is generated. Add another expense without editing the budget; verify the same alert is not duplicated.
8. Test over-budget priority (AT-21): set spending to EGP 790 and then add EGP 210. Verify one OverBudget alert is generated and a Threshold alert is suppressed for that same crossing transaction.
9. Test alert severity transition: reach the threshold in one transaction, then exceed the budget in a later transaction. Verify the later OverBudget alert can be generated once and is not downgraded by later recalculations.
10. Edit the budget and verify its alert state/history is reset, then re-evaluate the current spending against the edited threshold/amount.
11. Delete a budget with expenses. Verify the budget and its alerts are removed but the expense records remain visible in Expense History as unbudgeted records.
12. Register a second user and verify that the second user cannot read, edit or delete the first user's budgets, expenses or alerts.
13. Stop and restart the Flask process; verify budget, expense and alert records persist.

### AT-21 interpretation note

The provided AT-21 example adds EGP 210 to EGP 790 against EGP 1,000, which reaches exactly 100%. The glossary and FR-21 say over-budget means spending exceeds the budget, but AT-21 expects OverBudget at exactly the limit. The current implementation follows the explicit AT-21 acceptance example (`spent >= budget amount`). Record this interpretation in the report if the assessor asks about the discrepancy.

## Stage 7 — dashboard, summaries and final acceptance (AT-22 to AT-25)

| ID | Steps | Expected result | Result |
|---|---|---|---|
| MT-28 / AT-22 | Add one future appointment, one future event, one pending task, one active goal and one current-period budget with an expense. Open Dashboard. | All four fixed sections display the correct user-owned records, progress and budget totals; each section has a working navigation link. | Not run on target machine |
| MT-29 / AT-23 | Record expenses in November and December. Open Summaries and select 1–31 December 2026. | The financial total contains only December expenses. Category totals and matching records agree. | Not run on target machine |
| MT-30 / UC-18 empty state | Apply a date/category/goal filter that matches no records. | `No results for the selected filters` is displayed and filter controls remain available. | Not run on target machine |
| MT-31 / AT-24 | Create records in multiple modules, log out, stop and restart the Flask process, log in again. | Previously committed records are intact in their respective modules and dashboard/summary views. | Not run on target machine |
| MT-32 / AT-25 | Submit an expense form with an invalid amount but valid date, category and description. | A field-specific amount error appears; date, category and description remain in the form. | Not run on target machine |
| MT-33 / Summary privacy | Create separate accounts A and B with different goals and expenses; inspect each Summaries page while logged in as that account. | Each account sees only its own financial and goal-progress data. | Not run on target machine |

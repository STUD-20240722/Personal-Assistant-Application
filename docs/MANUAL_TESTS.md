# Manual test record — Stage 1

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

Automated checks in `tests/` have been executed in the build environment; see README for the result and the Flask runtime caveat.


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


## Stage 4 — goals and progress

| ID | Steps | Expected result | Result |
|---|---|---|---|
| MT-11 | Open Goals; create a goal with title and target value 100 | Goal appears as Active at 0% | Not run in build environment |
| MT-12 | Record progress increment 50 | Current progress is 50 / 100 and percentage is 50%; history contains +50 | Not run in build environment |
| MT-13 | Record another 50 | Goal enters Pending completion and asks for confirmation | Not run in build environment |
| MT-14 | Confirm completion | Goal state changes to Completed | Not run in build environment |
| MT-15 | Reach 100%, then choose Keep active | Goal returns to Active; after increasing target, progress can continue | Not run in build environment |
| MT-16 | Create date-only goal with a past target date | Elapsed-time progress is 100% and completion prompt appears once | Not run in build environment |
| MT-17 | Create goal, record progress, delete with browser confirmation | Goal and all associated progress history are permanently deleted | Not run in build environment |
| MT-18 | Log in as another user and attempt to open the goal using its URL/ID | Other user receives not-found behavior and cannot see the goal/history | Not run in build environment |
| MT-19 | Restart application and revisit Goals | Goals and progress history persist | Not run in build environment |

## Stage 5 — events and reminders (AT-15, AT-16)

| ID | Steps | Expected result | Result |
|---|---|---|---|
| MT-20 | Open Events and create an event with title, date/time, location and description | Event is saved and appears in chronological order | Not run in build environment |
| MT-21 | Create an event with No notification | Event is saved; no notification row is created | Not run in build environment |
| MT-22 | Create an event with a 1 hour reminder and inspect the `notifications` table | Exactly one Scheduled reminder exists, with `offset_minutes = 60` and a scheduled time one hour before the event | Not run in build environment |
| MT-23 | Edit the event and change reminder from 1 hour to 5 minutes | Previous Scheduled row becomes Cancelled and one replacement Scheduled row uses `offset_minutes = 5` | Not run in build environment |
| MT-24 | Edit the event and select No notification | Pending reminder is cancelled; no replacement reminder is created | Not run in build environment |
| MT-25 | Create an event whose reminder becomes due in a few seconds while `python run.py` remains running | Scheduler marks it Fired once; an in-app banner appears; browser Notification API also presents it if permission is granted and page remains open | Not run in build environment |
| MT-26 | Close browser while leaving local server running until reminder is due; then reopen | The fired, unread reminder is displayed in-app on next visit | Not run in build environment |
| MT-27 | Delete an event with confirmation | Event and its associated notification rows are permanently removed | Not run in build environment |
| MT-28 | Sign in as another user and query pending notifications or acknowledge the first user's notification ID | No private reminder is returned or acknowledged | Not run in build environment |
| MT-29 | Create an event in the past | Warning appears, but event is saved (UC-10 alternate flow A1) | Not run in build environment |

**Platform note:** The local scheduler runs while the Python process launched by `python run.py` is running. Browser Notification API delivery requires an open page. Reminders due while the browser is closed but the server is running are persisted and shown in-app when the user returns. Guaranteed OS-native delivery while both the browser and local server are stopped requires a native/background adapter and is not claimed by this web prototype.

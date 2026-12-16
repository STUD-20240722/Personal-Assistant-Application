# Personal Assistant Application — Working Prototype

A local-first Python web prototype based on the supplied **Personal Assistant Application** specification.
The project currently includes the Stage 1 foundation, account/profile/security flows, record-level ownership for
implemented repositories, appointment/task management with scheduling conflict warnings, goal management with progress history and
completion confirmation, and event management with persistent local reminders. The Dashboard currently displays
active goal progress; full dashboard aggregation and filtered summaries remain for a later stage.

> **Current boundary:** Budget/expense workflows, complete four-section dashboard aggregation and filtered
> summaries remain for later stages.

## 1. Technology

- Python 3.11+
- Flask 3.x for the web MVC adapter
- SQLite for persistent local storage
- Python standard library `hashlib.pbkdf2_hmac` for salted one-way password hashing
- pytest for automated tests

No cloud database, bank API, external calendar, third-party notification service or CDN is required.

## 2. Run locally

### Windows PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run.py
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

Open `http://127.0.0.1:5000` in your browser. The app creates `instance/personal_assistant.db` automatically.

For a stable deployment secret, set `SECRET_KEY` in the server environment. For a custom database file, set
`DATABASE_PATH`. The development entry point binds only to localhost.

## 3. Run tests

```bash
python -m pytest -v
```

The current automated suite covers:

- AT-01–AT-04 registration, authentication, profile updates and password changes
- AT-05 owner isolation for appointment/task records and goal records/history
- AT-06–AT-08 appointment validation, date filtering and confirmed deletion
- AT-09–AT-11 task enum values, status updates and filters
- AT-12 task/appointment conflict warnings and explicit overrides
- AT-13 goal deletion cascades to progress history
- AT-14 numeric goal progress percentage calculation (50 / 100 = 50%)
- AT-15 event creation and chronological event listing
- AT-16 reminder offset persistence, due-time firing, read acknowledgement, rescheduling and cancellation
- Goal completion confirmation, date-only goal progress and owner isolation
- SQLite persistence, schedule-item inheritance, schema constraints and cascade/retention rules
- optional Flask route/integration checks (automatically skipped if Flask is not installed)

Remaining Section 10 acceptance tests AT-17 through AT-25 cover Finance, Dashboard and Summaries.

## 4. Current requirement implementation map

| Specification | Current implementation |
|---|---|
| FR-01 | Registration, unique normalized email, password policy and display name |
| FR-02 | Login, server-side session and generic authentication error |
| FR-03 | View/update own display name |
| FR-04 | Verify current password, validate/hash new password; session retained |
| FR-05 | Appointment, task and goal repositories enforce owner scoping in every read, update and delete; future feature repositories will use the same contract |
| FR-06–FR-12 | Appointment/task CRUD, appointment date filters and calendar agenda, task enum/status filters, and schedule conflict warnings with explicit override |
| FR-13 | Goal CRUD; deleting a goal cascade-deletes all its progress history |
| FR-14 | Add progress, calculate percentages for numeric/date-only targets, prompt at 100% and record completion decision |
| FR-15 | Event CRUD, chronological list and field validation |
| FR-16 | One optional event reminder offset (5 minutes, 1 hour or 1 day); reminder updates/cancellation on event edit/delete; local scheduler, persisted fired notifications and in-app/browser presentation |
| FR-22 (partial) | Dashboard displays active and pending-completion goal progress; other three sections are not yet connected |
| FR-24 | SQLite-backed account, appointment, task, goal and progress data persists across process restarts |
| FR-25 | Boundary validation in account use cases; field-level errors retain submitted form values |
| C-01 | SQLite file persistence |
| C-02 / NFR-04 | Salted PBKDF2-HMAC-SHA256 password hashes |
| C-03 | Validation in service boundary and SQLite constraints |
| C-06 / NFR-05 | Owner foreign keys; appointment, task, goal and event repositories include `owner_id` in read/update/delete predicates; notification reads and acknowledgements are owner-scoped |
| C-07 / NFR-06 | Same login error for unknown email and incorrect password |
| C-13 / NFR-07 | Core dependencies run locally; no external service is required |
| C-14 / NFR-14 | No personal or financial data is transmitted to third parties |
| NFR-15 | Separated feature modules and dependency-injected services/repositories |
| NFR-16 / BR-15 | External integration ports can be added without coupling them to offline services |

## 5. MVC and SOLID structure

- **View:** `app/templates/` and `app/static/`
- **Controller:** `app/controllers/`
- **Model/domain:** `app/models/`
- **Services:** `app/services/` — use-case and business-rule orchestration
- **Repositories:** `app/repositories/` — persistence abstraction and SQLite implementation
- **Infrastructure:** `app/infrastructure/` — SQLite, password hashing, timestamp serialization

The Flask application factory is the composition root. It injects the repository and password-hasher abstractions
into `AuthService`; controllers depend on the service rather than SQL statements or hash implementation details.

## 6. Domain model refinements

`ScheduleItem` is an abstract base class. `Appointment`, `Task` and `Event` inherit from it and implement
`start_datetime()`, providing a polymorphic scheduling contract. The enums constrain task priority/status,
goal status and event notification offsets to the values in the PDF.

`GoalProgress` is represented as a separate entity because the specification requires progress history and
cascade deletion. `GoalService` owns UC-08/UC-09 and depends on `GoalRepositoryPort`; the SQLite repository
scopes every read/write to `owner_id` and writes a progress increment plus its history row atomically. The `Goal`
model includes `start_date` to calculate date-only goal progress under BR-14. An internal
`completion_prompt_dismissed` flag prevents the date-only completion prompt from reappearing after a user declines;
`Database.initialize()` migrates an existing database to add this column without deleting records. `Event` has one
`NotificationOffset`; the SQLite event aggregate repository updates the event and its scheduled reminder in one
database transaction. `NotificationRepositoryPort` claims due reminders once, persists `Fired` status and supports
owner-scoped in-app acknowledgement. `Database.initialize()` also adds the `read_at` column to existing Stage 4
notification tables. `Budget.category_key` makes the “all categories” case participate in SQLite's uniqueness rule, even when the
optional category is NULL. Expenses deliberately have no budget foreign key so deleting a budget retains expenses.

## 7. Refined design model (Mermaid)

```mermaid
classDiagram
    class User {
      +UUID id
      +String email
      -String passwordHash
      +String displayName
    }
    class ScheduleItem {
      <<abstract>>
      +UUID id
      +String title
      +UUID ownerId
      +start_datetime()* datetime
    }
    class Appointment {
      +DateTime startTime
      +DateTime endTime
      +String location
      +String notes
    }
    class Task {
      +DateTime dueDate
      +TaskPriority priority
      +TaskStatus status
      +update_status(status)
    }
    class Event {
      +DateTime eventDateTime
      +String location
      +String description
      +NotificationOffset notificationOffset
    }
    class Goal {
      +UUID id
      +String title
      +Decimal targetValue
      +Date targetDate
      +Date startDate
      +Decimal currentProgress
      +GoalStatus status
      +calculatePercentage()
    }
    class GoalProgress {
      +UUID id
      +UUID goalId
      +Decimal amount
      +DateTime recordedAt
    }
    class Budget {
      +UUID id
      +Date periodStart
      +Date periodEnd
      +Decimal amount
      +String category
      +Integer alertThreshold
      +Boolean alertGenerated
    }
    class Expense {
      +UUID id
      +Decimal amount
      +Date expenseDate
      +String category
      +String description
    }
    User "1" --> "0..*" ScheduleItem : owns
    ScheduleItem <|-- Appointment
    ScheduleItem <|-- Task
    ScheduleItem <|-- Event
    User "1" --> "0..*" Goal : owns
    Goal "1" --> "0..*" GoalProgress : history (cascade)
    User "1" --> "0..*" Budget : owns
    User "1" --> "0..*" Expense : records
    Budget ..> Expense : aggregates by period/category
```

## 8. Important implementation notes

1. All repository methods for personal records must receive an authenticated `owner_id`; never fetch/update/delete a
   personal record by its ID alone.
2. Timestamps are stored as ISO-8601 text with a UTC offset. Browser date/time controls must submit the device's
   offset (for example, `new Date(value).toISOString()` only if the application explicitly chooses UTC; to retain
   the local offset, construct the ISO value with the browser's `getTimezoneOffset()`). Do not assume the server's
   timezone is the user's device timezone.
3. Financial values are represented with `Decimal` in domain models; avoid binary floating-point calculations.
4. Version 1 is single-currency EGP. No currency conversion, bank API or external calendar integration is present.
5. The local Time Scheduler runs while `python run.py` is running. It persists reminders as fired, and the web
   client displays them as in-app banners; when browser permission is granted, the browser Notification API is
   also used while a page is open. If the local server or operating system is stopped at the reminder time, the
   reminder is caught up and shown in-app on the next visit. Guaranteed OS-native delivery while both the browser
   and local server are fully closed requires a platform-specific background adapter; this web prototype does not
   claim that guarantee.

## 9. Manual smoke test — account foundation

1. Start the app and open `/register`.
2. Register with a unique email, display name and password such as `Student2026`.
3. Confirm the dashboard opens and displays its four sections.
4. Open Profile, change the display name, save, and verify the new name appears on the dashboard.
5. Attempt a password change with an incorrect current password; verify an error is shown.
6. Change the password with the correct current password and a valid new password.
7. Log out and log back in with the new password.
8. Stop and restart the application; log in again and verify the account remains available.
9. Attempt login with an unknown email and with a wrong password; the user-facing error must be identical.

## 11. Events and reminders manual smoke test

1. Sign in and open **Events**. Create an event with a title, date/time, location and description; verify it appears in chronological order.
2. Create another event with no reminder and verify the event is saved without a notification row.
3. Create an event with a **1 hour** reminder. Inspect SQLite `notifications` and verify one `Scheduled` row with `offset_minutes = 60` and `scheduled_for` exactly one hour before the event.
4. Edit that event to use a **5 minutes** reminder. Verify the former scheduled notification becomes `Cancelled` and one new `Scheduled` row exists with `offset_minutes = 5`.
5. Edit the event and choose **No notification**. Verify its pending reminder is cancelled and no new reminder is scheduled.
6. Create an event whose reminder time is due within a few seconds. Keep `python run.py` running and verify the reminder changes to `Fired` and appears as an in-app banner. If browser notification permission is granted, verify the browser notification also appears while the page is open.
7. Close the browser but keep the local server running until a reminder becomes due; reopen the application and verify the persisted reminder appears as an in-app banner.
8. Delete an event and verify it is permanently deleted and its associated reminder rows are removed by the event foreign-key cascade.
9. Sign in as another user and verify that event pages, reminder lists and acknowledgement endpoints cannot expose or modify the first user's reminders.
10. Create an event in the past; verify the system warns but allows saving, as UC-10 specifies.

**Platform limitation:** Browser Notification API notifications require an open page. The local scheduler catches up reminders when the app is next accessed, but guaranteed operating-system notifications while both the browser and local Python process are stopped require a separate native/background adapter.

## 12. Goals manual smoke test

1. Sign in and open **Goals**. Create a goal with a title and numeric target value of `100`; confirm its initial progress is `0%`.
2. Record progress of `50`; confirm the displayed current value is `50 / 100` and the percentage is `50%`.
3. Open the progress history and confirm the `+50` entry appears.
4. Record another `50`; confirm that the goal enters **Pending completion** and asks whether it is complete.
5. Choose **Keep active**; confirm the goal returns to Active. Edit the target to `150`, record `50`, and confirm progress continues without losing its existing value.
6. Create a date-only goal with a target date in the past. Confirm the elapsed-time calculation is `100%` and the completion prompt appears. Choose **Keep active** and confirm it is not prompted repeatedly.
7. Create another goal, add progress, and delete it after the browser confirmation. Confirm its progress history is also deleted.
8. Sign in as a second user and confirm the first user's goals and progress history are not visible or accessible.
9. Restart the app and verify goals and progress history remain.

## 11. Known prototype limitations

- The Flask adapter requires installation from `requirements.txt`. The build environment used to generate this package did not have Flask installed and could not reach the package index, so Flask route execution was not run here. The framework-independent domain, service, repository and SQLite tests are runnable independently.
- This is a prototype foundation, not a production deployment. Before public deployment, add CSRF protection, HTTPS, secure environment configuration, request throttling and a production WSGI server.


## Current implementation status

Stages 1–4 are implemented for the current feature set: application foundation, owner-scoped repositories, appointments/tasks/conflict detection, and goals/progress tracking. Events, finance, full dashboard aggregation and summaries are still planned. The framework-independent suite is runnable with pytest. Flask web integration tests are included but may be skipped in an environment where Flask is not installed.

After launching the app, use **Appointments**, **Tasks** and **Goals** in the top navigation. Scheduling conflict checks are advisory: the app displays matching commitments and requires an explicit **Save anyway** action before persisting a conflicting appointment or task. Goals support numeric targets, date-only progress, progress history, an explicit completion decision and permanent deletion with cascade removal of progress records.

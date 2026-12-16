# Personal Assistant Application — Working Prototype

A local-first Python web prototype based on the supplied **Personal Assistant Application** specification.
The project currently includes the Stage 1 foundation, account/profile/security flows, record ownership for
implemented scheduling repositories, and working appointment/task management with scheduling conflict warnings.

> **Current boundary:** Goals, events and reminders, budgets and expenses, live dashboard aggregation and
> filtered summaries remain for later stages. Their initial domain/schema definitions are present, but their
> full feature workflows are not yet exposed.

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
- AT-05 ownership isolation for appointments and tasks
- AT-06–AT-08 appointment validation, date filtering and confirmed deletion
- AT-09–AT-11 task enum values, status updates and filters
- AT-12 task/appointment conflict warnings and explicit overrides
- SQLite persistence, schedule-item inheritance, schema constraints and cascade/retention rules
- optional Flask route/integration checks (automatically skipped if Flask is not installed)

The remaining Section 10 acceptance tests will be added as Goals, Events, Finance, Dashboard and Summaries are implemented.

## 4. Current requirement implementation map

| Specification | Stage 1 implementation |
|---|---|
| FR-01 | Registration, unique normalized email, password policy and display name |
| FR-02 | Login, server-side session and generic authentication error |
| FR-03 | View/update own display name |
| FR-04 | Verify current password, validate/hash new password; session retained |
| FR-05 | Appointment/task repositories enforce owner scoping in every read, update and delete; remaining feature repositories will follow the same contract |
| FR-06–FR-12 | Appointment/task CRUD, appointment date filters and calendar agenda, task enum/status filters, and schedule conflict warnings with explicit override |
| FR-24 | SQLite-backed account, appointment and task data persists across process restarts |
| FR-25 | Boundary validation in account use cases; field-level errors retain submitted form values |
| C-01 | SQLite file persistence |
| C-02 / NFR-04 | Salted PBKDF2-HMAC-SHA256 password hashes |
| C-03 | Validation in service boundary and SQLite constraints |
| C-06 / NFR-05 | Owner foreign keys; implemented appointment/task repository queries include `owner_id` in read/update/delete predicates |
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
cascade deletion. The `Goal` model includes `start_date` to calculate date-only goal progress under BR-14.
`Budget.category_key` makes the “all categories” case participate in SQLite's uniqueness rule, even when the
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
5. Native notifications while the browser is fully closed require a later platform-specific adapter. Stage 1 only
   defines the persistence structure and notification offset domain value.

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

## 10. Known prototype limitations

- The Flask adapter requires installation from `requirements.txt`. The build environment used to generate this package did not have Flask installed and could not reach the package index, so Flask route execution was not run here. The framework-independent domain, service, repository and SQLite tests are runnable independently.
- This is a prototype foundation, not a production deployment. Before public deployment, add CSRF protection, HTTPS, secure environment configuration, request throttling and a production WSGI server.


## Current implementation status

Stage 1 (application foundation), Stage 2 (ownership enforcement for the repositories currently implemented), and Stage 3 (appointments/tasks/conflict detection) are implemented. The current source suite has 29 passing tests in the build environment; Flask route tests are included but were skipped there because Flask was not installed in that environment.

After launching the app, use **Appointments** and **Tasks** in the top navigation. Scheduling conflict checks are advisory: the app will display matching commitments and require an explicit **Save anyway** action before persisting a conflicting appointment or task.

Stage 4 (Goals), Stage 5 (Events/reminders), Stage 6 (Budgets/expenses), and Stage 7 (live dashboard and summaries) remain to be implemented. The schema includes their planned tables, but those screens and use cases are not yet complete.

# Personal Assistant Application — Working Prototype

A local Python web prototype implementing the supplied **Personal Assistant Application** specification. It uses Flask for the MVC web adapter, SQLite for persistent offline storage, and pytest for automated verification.

## 1. Implemented scope

| Module | Implemented functionality |
|---|---|
| Account and Profile | Registration, login/logout, secure password hashing, profile editing, password change |
| Appointments | Create, view, edit, delete, chronological ordering and date-range filtering |
| Tasks | Create, view, edit, delete, priority/status/due-date filtering and status updates |
| Conflict Detection | Appointment overlap and task-deadline conflict warnings; explicit override or cancel |
| Goals | CRUD, numeric/date-only progress, progress history, completion confirmation and cascade deletion |
| Events | CRUD, optional location/description, one reminder offset, rescheduling and cancellation |
| Budgets | Create/edit/delete, date period, optional category, positive EGP amount, 1–100% alert threshold, duplicate prevention |
| Expenses | Create/edit/delete, period/category filters, EGP amounts and automatic budget recalculation |
| Budget Status and Alerts | Total, remaining, usage percentage, threshold/over-budget alerts, per-period deduplication and over-budget precedence |
| Dashboard | Live four-section aggregation: upcoming appointments/events, pending tasks, active and pending-completion goals, and current-period budget status |
| Summaries | Filtered financial activity and goal-progress summaries; date, category, goal status, goal, task priority and task status controls; no-results state |

## 2. Technology

- Python 3.11+
- Flask 3.x for the MVC web adapter
- SQLite for persistent local storage
- `hashlib.pbkdf2_hmac` for salted one-way password hashing
- `Decimal` for finance calculations
- pytest for automated tests

No cloud database, bank API, external calendar, third-party push service or CDN is required for the offline core.

## 3. Run locally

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


## 4. Run automated tests

```bash
python -m pytest -v
```
Current automated coverage includes:

- AT-01–AT-04: registration, authentication, profile updates and password changes
- AT-05: record-level owner isolation
- AT-06–AT-12: appointment/task validation, CRUD, filtering, enum values and conflict override
- AT-13–AT-14: goal cascade deletion and numeric progress percentage
- AT-15–AT-16: event creation, optional reminder scheduling, rescheduling, cancellation and due reminder handling
- AT-17–AT-21: budget/expense validation, CRUD, totals, remaining amount, threshold alerts, over-budget priority and deduplication
- Finance ownership and filtering, expense retention on budget deletion, budget alert reset on edit, and Time Scheduler budget re-evaluation
- SQLite persistence, schema constraints, model inheritance and cascade/retention rules
- AT-22: dashboard service aggregates all four fixed sections from the account-owned module services.
- AT-23: summary service applies date/category filters to expenses and date/goal-status/goal filters to progress history; task priority/status controls filter supporting task context.
- AT-24: SQLite data is tested across database adapter/application re-open.
- AT-25: invalid submission tests verify field-level errors and preservation of other submitted form values.
- Optional Flask web-route tests for all implemented screens, including dashboard, summaries, restart and form-value preservation.

## 5. Finance rules implemented

- Version 1 is single-currency: EGP only.
- Budget amount must be greater than zero; alert threshold must be an integer from 1 through 100 and defaults to 80%.
- Only one budget can exist for the same owner, exact start/end period and normalized category. A blank category means all categories.
- A category budget counts only expenses in that category; an all-category budget counts all expenses in its period.
- Expenses are independent records, not cascade-linked to a budget. Deleting a budget retains its expenses as unbudgeted records.
- Expense create/edit/delete triggers recalculation of all of that owner's budgets.
- Threshold and over-budget alerts are each deduplicated per budget period. An expense mutation that crosses both conditions at once emits OverBudget only. If the threshold alert occurred earlier, a later transition to OverBudget can emit the higher-severity alert.
- `alert_generated` is set after an alert and is cleared only when the budget is edited; changing the period is a budget edit and resets the alert history for that budget.


## 6. Notifications and offline behavior

Event reminders are stored in SQLite and checked by the local Time Scheduler. Budget alerts are re-evaluated periodically by the same scheduler and immediately after expense or budget mutations. Alerts are stored locally and presented in the app's Finance / Budget Status views.

Browser Notification API presentation requires an open browser page and permission. Event reminders are persisted while the app is closed and are surfaced in-app on the next visit. Guaranteed device-native delivery while both browser and server are stopped needs a platform-specific native adapter and is not claimed by this browser prototype.

## 7. Architecture

- `app/models/`: domain entities and enums
- `app/controllers/`: Flask MVC controllers
- `app/services/`: business rules and use cases
- `app/repositories/`: repository contracts and SQLite adapters
- `app/infrastructure/`: SQLite, password hashing, time-zone helpers and scheduler
- `app/integrations/`: stable optional integration ports
- `app/templates/` and `app/static/`: user interface
- `tests/unit/` and `tests/integration/`: automated checks
- `docs/`: refined design, implementation plan and manual test record

Domain models do not depend on Flask or SQLite. Services depend on repository abstractions. Controllers do not calculate budgets or execute SQL. Each user-owned read, update and delete is scoped by the authenticated `owner_id`.

## 8. Final stage status

- Dashboard (FR-22 / AT-22): implemented through `DashboardService`, which aggregates the four fixed sections without mutating source records.
- Summaries (FR-23 / AT-23): implemented through `SummaryService`; date/category filters apply to finance, date/goal/status filters apply to goal progress, and priority/task-status filters apply to a small supporting task-context section. The specification lists priority in UC-18 but neither Goal nor Expense has a priority attribute, so task context is the explicit interpretation used rather than introducing an undocumented priority field to those entities.
- Persistence (FR-24 / AT-24): local SQLite is the persistent source of truth; unit-level reopen checks and an optional Flask restart route test are included.
- Validation preservation (FR-25 / AT-25): controllers re-render forms with submitted values and field-level errors; a web test verifies this for expense entry.
- Remaining release activity: run all Flask integration tests and manual browser tests on the target machine, record pass/fail results, and capture evidence screenshots for the submission.

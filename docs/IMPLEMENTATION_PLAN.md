# Implementation sequence and acceptance-test traceability

| Stage | Scope | Status | Primary tests |
|---|---|---|---|
| 1 | Architecture, domain classes, SQLite schema, account/profile/security foundation | Implemented | AT-01–AT-04 |
| 2 | Record-level ownership enforcement in implemented repositories | Implemented | AT-05 |
| 3 | Appointment/task CRUD, date and enum filters, status updates and conflict detection | Implemented | AT-06–AT-12 |
| 4 | Goal CRUD, progress history, percentage and completion prompt | Implemented | AT-13–AT-14 |
| 5 | Event CRUD, single reminder offset and local notification adapter | Implemented | AT-15–AT-16 |
| 6 | Budget/expense CRUD, recalculation, alerts, precedence and deduplication | Implemented | AT-17–AT-21 |
| 7 | Full dashboard aggregation, filtered summaries and final acceptance testing | Implemented; target-machine web checks remain | AT-22–AT-25 |

## Refined architectural rules

- Domain entities do not open database connections or import Flask.
- Controllers translate HTTP requests into service calls; they do not implement business rules.
- Services depend on focused repository ports.
- Repository implementations own SQL and scope every user-owned read, update and delete by `owner_id`.
- SQLite constraints duplicate important boundary validation as a second line of defense.
- Finance amounts are parsed and calculated with `Decimal`; no external banking or currency service is used.
- Budget and expense records are independent. Deleting a budget does not cascade to expense records.
- Budget edits reset alert history and the generated flag; expense mutations do not reset the deduplication state.
- A scheduling conflict is an advisory result. A record is not persisted until the user explicitly confirms an override.
- Date-time form values are tagged with the browser's device UTC offset and persisted as ISO-8601 values.

## Acceptance-test traceability — account, scheduling, goals and events

| Test | Implementation | Evidence |
|---|---|---|
| AT-01–AT-04 | `AuthService`, `AuthController`, `SQLiteUserRepository`, password hasher | `tests/unit/test_auth_service.py` and account route tests |
| AT-05 | Appointment, task, goal, event, budget and expense repositories require owner-scoped lookup/update/delete | `tests/unit/test_scheduling_services.py`, `test_goal_service.py`, `test_event_service.py`, `test_finance_services.py` |
| AT-06 | Appointment rejects end time not strictly after start | `tests/unit/test_scheduling_services.py` |
| AT-07 | Appointment chronological list and inclusive date-range filter | `tests/unit/test_scheduling_services.py` |
| AT-08 | Appointment deletion requires explicit confirmation | `tests/unit/test_scheduling_services.py` |
| AT-09–AT-11 | Task enums, status changes and filters | `tests/unit/test_scheduling_services.py` |
| AT-12 | Appointment/task conflict detection and explicit override | `tests/unit/test_scheduling_services.py` |
| AT-13 | Goal deletion cascade removes progress history | `tests/unit/test_goal_service.py` and `tests/integration/test_sqlite_schema.py` |
| AT-14 | Numeric progress `50 / 100` displays `50%` | `tests/unit/test_goal_service.py` |
| AT-15 | Event creation and persistence | `tests/unit/test_event_service.py` |
| AT-16 | Single reminder offset, due-time firing, read acknowledgement, rescheduling and cancellation | `tests/unit/test_event_service.py` |

## Finance implementation traceability — AT-17 through AT-21

| Test | Implementation | Evidence |
|---|---|---|
| AT-17 | `BudgetService` rejects amount `<= 0`; field error maps to `amount` | `tests/unit/test_finance_services.py::test_at17_negative_budget_amount_is_rejected` |
| AT-18 | `ExpenseService.create` validates and persists expense; then calls `BudgetService.evaluate_for_owner` to recalculate budget totals | `tests/unit/test_finance_services.py::test_at18_expense_is_saved_and_budget_recalculated` |
| AT-19 | Expense update persists new amount/date/category and re-evaluates affected budgets | `tests/unit/test_finance_services.py::test_at19_expense_edit_recalculates_budget_totals` |
| AT-20 | Budget status computes `remaining = budget - expenses`; example 1,000 - 400 = 600 | `tests/unit/test_finance_services.py::test_at20_remaining_budget_math_is_600_for_1000_less_400` |
| AT-21 | A single mutation crossing both threshold and 100% emits OverBudget and suppresses Threshold; alert rows prevent duplicates | `tests/unit/test_finance_services.py::test_at21_direct_jump_to_budget_limit_generates_over_budget_only` |

### Finance-specific design decisions

- `BudgetRepositoryPort` and `ExpenseRepositoryPort` are separate contracts, following Interface Segregation.
- `SQLiteBudgetRepository` owns budget persistence, normalized category uniqueness and period-scoped alert history.
- `SQLiteExpenseRepository` owns expense persistence, structured filters and exact `Decimal` summation of individual records.
- `BudgetService` owns validation, budget lifecycle, status calculation and alert state transitions.
- `ExpenseService` owns expense CRUD and invokes budget recalculation after create, edit and delete.
- `FinanceController` only maps HTTP requests to services and renders views.
- `LocalTimeScheduler` periodically re-evaluates budget alerts for owners with budgets, in addition to event reminders.

### Alert semantics and source boundary

Budget alert records are unique by `(budget_id, period_start, period_end, alert_type)`, so each alert type can occur once per budget period. If one expense mutation crosses both the alert threshold and the budget limit, `OverBudget` is inserted and `Threshold` is suppressed. If a prior transaction already emitted `Threshold`, a later transition to `OverBudget` may emit the higher-severity alert.

**AT-21 contains an internal arithmetic/wording inconsistency:** it specifies spending of 790 plus an expense of 210 against a budget of 1,000 and expects `Over-Budget`, although this equals the budget amount. The glossary and FR-21 describe over-budget as spending that exceeds the budget. The prototype follows the explicit AT-21 expected result at exactly 100% (`spent >= budget amount`) and documents this interpretation in the README and test.

## Conflict semantics

- Appointment intervals are half-open `[start, end)`: adjacent appointments do not overlap.
- A task deadline conflicts when `appointment.start <= task.due_date < appointment.end`.
- The edited record is excluded from its own conflict check.
- The service returns conflicts without saving; the second form submission explicitly overrides the warning.

## Final integration — dashboard and summaries (AT-22 / AT-23)

| Requirement | Implementation | Evidence |
|---|---|---|
| AT-22 | `DashboardService` combines upcoming appointments/events, non-completed tasks, active/pending-completion goals and current-period budget statuses. `DashboardController` supplies the read-only snapshot to the fixed four-section dashboard. | `tests/unit/test_dashboard_summary_services.py::test_at22_dashboard_aggregates_all_four_sections`; optional web check `tests/integration/test_dashboard_summary_web.py::test_at22_dashboard_renders_all_four_live_sections` |
| AT-23 | `SummaryService` filters expenses by date range/category and goal progress by date range/status/goal. Summary includes a supporting task-context section with due-date/priority/status filters because UC-18 explicitly names priority but the two main summary entities (Goal and Expense) have no priority attribute. | `tests/unit/test_dashboard_summary_services.py::test_at23_financial_summary_filters_to_selected_month`; `test_summary_applies_category_goal_status_priority_and_task_status_filters`; optional web check `test_at23_summary_filters_expenses_to_selected_month` |

The dashboard is read-only and delegates each calculation to the module service that owns the corresponding business rules. The summary page preserves filter controls when no results match and displays the exact empty-state message specified in UC-18.

## Final verification — AT-24 / AT-25

| Requirement | Implementation | Evidence |
|---|---|---|
| AT-24 | SQLite remains the persistent source of truth. Reopening the database adapter restores users' committed module data; the Flask restart route test creates a second application instance over the same database path. | Existing persistence tests plus optional web check `tests/integration/test_dashboard_summary_web.py::test_at24_data_survives_application_recreation` |
| AT-25 | Controllers keep submitted form values when a domain validation error occurs and associate the message with the invalid field. The summary controller likewise retains invalid filter values and shows a field-specific error. | Existing invalid-form service/controller tests plus optional web check `tests/integration/test_dashboard_summary_web.py::test_at25_invalid_expense_keeps_other_valid_form_values` |

## Final release activity

- Run `python -m pip install -r requirements.txt` and `python -m pytest -v` on the target machine.
- Manually verify registration/login, all module CRUD flows, conflict override/cancel, reminder behavior, finance alert behavior, dashboard aggregation, summary filters, empty states, logout/login persistence and process restart.
- Record Pass/Fail beside each manual test and capture browser screenshots for the submission.
- Native notifications after both browser and server shutdown remain platform-dependent, as documented in README; the current web prototype persists reminders and surfaces them in-app when reopened.

# Implementation sequence and acceptance-test traceability

| Stage | Scope | Status | Primary tests |
|---|---|---|---|
| 1 | Architecture, domain classes, SQLite schema, account/profile/security foundation | Implemented | AT-01–AT-04, persistence foundation |
| 2 | Record-level ownership enforcement in implemented repositories | Implemented for accounts, appointments and tasks; future repositories must follow the same owner-scoped contract | AT-05 |
| 3 | Appointment/task CRUD, date and enum filters, status updates and conflict detection | Implemented | AT-06–AT-12 |
| 4 | Goal CRUD, progress history, percentage and completion prompt | Implemented | AT-13–AT-14 |
| 5 | Event CRUD, single reminder offset, persisted Time Scheduler and in-app/browser notification presentation | Implemented (native closed-app delivery remains platform-specific) | AT-15–AT-16 |
| 6 | Budget/expense CRUD, recalculation, alert precedence/deduplication | Planned | AT-17–AT-21 |
| 7 | Aggregated dashboard, filtered summaries, full persistence and validation | Planned | AT-22–AT-25 |

## Refined architectural rules

- Domain entities do not open database connections or import Flask.
- Controllers translate HTTP requests into service calls; they do not implement business rules.
- Services depend on abstract repository/adapter ports.
- Repository implementations own SQL and must scope every user-owned record by `owner_id` in every read, update and delete.
- SQLite constraints duplicate important boundary validation as a second line of defense.
- A scheduling conflict is an advisory result. A record is not persisted until the user explicitly confirms an override.
- Date-time form values are tagged with the browser's device UTC offset and persisted as ISO-8601 values. Comparisons use timezone-aware Python date-times.

## Acceptance-test traceability for Stage 2 and Stage 3

| Acceptance test | Implementation | Evidence
|---|---|---|
| AT-05 | `SQLiteAppointmentRepository` and `SQLiteTaskRepository` constrain lookup, update and delete by both record ID and owner ID. Lists are scoped by owner ID. | `tests/unit/test_scheduling_services.py::test_at05_user_cannot_read_update_or_delete_another_users_records` |
| AT-06 | `Appointment.validate()` rejects an end date-time that is not strictly after the start. | `test_at06_appointment_rejects_end_time_not_after_start` |
| AT-07 | `AppointmentService.list()` filters inclusive date boundaries and returns chronological order. | `test_at07_appointments_are_chronological_and_date_range_filtered` |
| AT-08 | `AppointmentService.delete()` requires an explicit confirmation flag; the view also asks for browser confirmation. | `test_at08_appointment_delete_requires_confirmation_and_is_permanent` |
| AT-09 | `TaskService` accepts only Low/Medium/High and Not Started/In Progress/Completed. | `test_at09_task_creation_uses_exact_priority_and_status_enums` |
| AT-10 | Task status changes are persisted and completed items are styled distinctly. | `test_at10_task_status_can_be_marked_completed_and_reopened` |
| AT-11 | Task lists support status, priority and due-date filters. | `test_at11_task_list_filters_by_priority_status_and_due_date` |
| AT-12 | `ConflictService` detects appointment overlap and task deadlines within appointment windows; `SaveDecision` requires explicit override. | `test_at12_task_deadline_inside_appointment_warns_and_requires_override` |

## Acceptance-test traceability for Stage 4

| Acceptance test | Implementation | Evidence |
|---|---|---|
| AT-13 | `GoalService.delete()` requires confirmation; `SQLiteGoalRepository.delete()` uses both goal ID and owner ID; the `goal_progress.goal_id` foreign key cascades on deletion. | `tests/unit/test_goal_service.py::test_delete_goal_cascades_to_all_progress_history` |
| AT-14 | `GoalService.add_progress()` accumulates an increment, saves the history row atomically and calculates current/target × 100. | `tests/unit/test_goal_service.py::test_progress_update_accumulates_history_and_calculates_percentage` |

## Goal lifecycle and progress rules

- Newly created goals start as `Active`. A goal must have a numeric target value, a target date, or both.
- Numeric progress updates are increments, matching the Goal Detail wireframe's “Record Progress” field and progress-history entries. Updates must be numeric, non-negative and must not take the cumulative total above the target.
- Goal progress history is stored as separate `GoalProgress` records and is inserted in the same SQLite transaction as the updated goal total.
- Reaching 100% moves the goal to `PendingCompletion`; the user explicitly confirms `Completed` or returns it to `Active`.
- Date-only goal progress is elapsed days divided by total days between `start_date` and `target_date` (BR-14). Reaching 100% enters `PendingCompletion`; a dismissed prompt is not immediately repeated.
- Date-only goals do not accept numeric progress increments because their percentage is calculated from elapsed time.
- Goal reads, updates, deletes and progress-history reads are owner-scoped. Deletion is permanent and cascades to progress history.

## Conflict semantics

- Appointment intervals are treated as half-open intervals `[start, end)`. Therefore, two adjacent appointments where one ends at 11:00 and the next begins at 11:00 do not overlap.
- A task deadline conflicts when `appointment.start <= task.due_date < appointment.end`.
- Creating or editing an appointment checks both other appointments and existing task deadlines inside the proposed interval.
- Creating or editing a task checks appointments containing its due date-time.
- The edited record is excluded from its own conflict check.
- The service returns conflicts without saving. The second form submission uses `confirm_conflict=1` to explicitly override the warning.

## Remaining ownership work

The schema gives each user-owned entity an `owner_id` foreign key. Appointment, task and goal repositories enforce owner scoping. Event, Budget, Expense and Notification repositories must apply the same rule before those features are exposed. Goal progress reads are additionally restricted by both owner ID and goal ID; progress writes occur through the owner-scoped goal aggregate.


## Acceptance-test traceability for Stage 5

| Acceptance test | Implementation | Evidence |
|---|---|---|
| AT-15 | `EventService.create()` validates and saves the event; `SQLiteEventRepository` enforces owner scope and chronological listing. Past events generate a warning but remain saveable under UC-10 alternate flow A1. | `tests/unit/test_event_service.py::test_at15_create_event_persists_event_and_optional_reminder`; optional Flask route test in `tests/integration/test_events_web.py` |
| AT-16 | `NotificationOffset` restricts reminders to None, 5 minutes, 1 hour or 1 day. Event insert/update and reminder replacement occur in one SQLite transaction. `LocalTimeScheduler` claims due reminders once; fired notifications are displayed through the in-app banner and, with permission while the page is open, the browser Notification API. | `tests/unit/test_event_service.py::test_scheduler_fires_due_reminder_once_and_exposes_it_as_unread`; edit/cancel tests in the same module |

## Event and reminder lifecycle (UC-10, UC-11)

- An event must have a title and device-time-zone-aware date-time. Location and description are optional.
- Each event stores exactly one reminder choice: None, 5 minutes, 1 hour or 1 day before.
- Creating/updating an event and inserting/cancelling its scheduled reminder share a SQLite transaction through `SQLiteEventRepository`. Editing to a different offset cancels the old scheduled reminder and inserts the new one; editing to None cancels the pending reminder.
- The `LocalTimeScheduler` polls every two seconds while `python run.py` is running. A conditional status update ensures a scheduled reminder can only be claimed once.
- Fired reminders stay in SQLite until the owner acknowledges them. If the app is reopened after downtime, due reminders are caught up and shown as in-app banners. Reminder reads and acknowledgements always include `owner_id`.
- Deleting an event permanently removes it and its reminder records through `ON DELETE CASCADE`.
- Browser notification permission is optional and is used only while a browser page is open. A standard local web page cannot guarantee OS-native delivery with both the browser and local Python process stopped; this is documented as a remaining platform-specific adapter requirement rather than being claimed as complete.

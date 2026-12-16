# Refined design — Personal Assistant Application

## Architectural overview

```mermaid
flowchart TB
  V[View: HTML / CSS / JavaScript] <--> C[Controllers: Flask endpoints]
  C --> S[Application Services]
  S --> RP[Repository Ports]
  RP -. implemented by .-> R[SQLite Repositories]
  R --> DB[(Local SQLite database)]
  S --> NP[Notification Repository / Service Ports]
  NP --> DB
  NP -. browser presentation .-> DN[In-app banner / Browser Notification API]
  TS[Local Time Scheduler] --> NP
  S --> BP[Optional Bank Provider Port]
  BP -. disabled by default .-> OFF[Offline provider]
```

## MVC responsibilities

| Layer | Responsibility | Must not do |
|---|---|---|
| View | Render screens, collect input, show messages | Run business rules or issue SQL |
| Controller | Parse requests, invoke a service, choose response/view | Calculate budgets or own persistence logic |
| Model/domain | Represent business entities, invariants and enumerated states | Import Flask or connect to SQLite |
| Service | Execute use cases and coordinate domain rules | Render HTML or construct SQL |
| Repository | Persist and retrieve records, enforce owner scoping | Decide UI behavior |
| Infrastructure | Implement SQLite, password hashing and device adapters | Become a dependency of domain entities |

## SOLID decisions

1. **Single Responsibility:** `AuthController` handles HTTP account actions; `AuthService` implements registration/authentication rules; `SQLiteUserRepository` persists users; `PBKDF2PasswordHasher` hashes secrets.
2. **Open/Closed:** scheduling behavior is expressed by abstract `ScheduleItem`; concrete Appointment, Task and Event types implement `start_datetime()` without changing callers that use the common contract.
3. **Liskov Substitution:** each concrete scheduled item can be passed where a `ScheduleItem` is expected.
4. **Interface Segregation:** `UserRepositoryPort`, `PasswordHasherPort`, `DeviceNotificationPort` and `BankAccountProviderPort` expose focused contracts rather than one large service interface.
5. **Dependency Inversion:** `AuthService` receives repository and hasher ports; Flask controllers receive services. SQLite and the chosen hash implementation are wired only in the application factory.

## Domain model refinements

- `ScheduleItem` is abstract and owns the common identity, title and owner fields. `Appointment`, `Task` and `Event` provide concrete scheduling behavior.
- `GoalProgress` is a separate entity because progress updates need their own history and must be cascade-deleted with the owning goal.
- `EventReminder` is a read model for due event notifications. An event stores one `NotificationOffset`, and reminder persistence is updated with the event in one SQLite transaction.
- `Goal.start_date` is included to make BR-14 date-only progress computable against the target date.
- `Budget.category_key` is a non-null normalized value used for uniqueness; an empty key represents an all-category budget so NULL semantics cannot permit duplicates.
- `Expense` is not linked to a budget with a cascading foreign key: the PDF explicitly requires expenses to remain after a budget is deleted.
- All user-owned tables include `owner_id` with a foreign key to `users`. Feature repositories must include `owner_id` in every read/update/delete predicate; record IDs alone are not authorization.
- `BudgetAlert` uses a unique key by budget, period and alert type, allowing threshold and over-budget alerts to be deduplicated independently.

## State models retained for implementation

- Task: `Not Started` ↔ `In Progress` ↔ `Completed`, with reopening permitted as described in Section 14.
- Goal: `Active` → `PendingCompletion` → (`Completed` or back to `Active`); deletion is terminal.
- Budget: `Active`, `ThresholdReached`, `OverBudget`; editing/period rollover resets alert generation according to BR-11.

## Source alignment

The design is based on the supplied PDF's Sections 2, 5, 7, 10, 11, 12, 13 and 14. This refinement adds service/repository boundaries and the `GoalProgress` entity needed to implement the listed behavior while preserving the core classes and inheritance in Section 11.


## Scheduling use-case flow (UC-05, UC-06, UC-07)

```mermaid
sequenceDiagram
    actor User
    participant View as Appointment / Task View
    participant Controller as SchedulingController
    participant Service as AppointmentService / TaskService
    participant Conflict as ConflictService
    participant Repo as SQLite Repositories
    User->>View: Submit form
    View->>Controller: POST form + device offset
    Controller->>Service: create/update(owner_id, data, override=false)
    Service->>Conflict: check proposed schedule
    Conflict->>Repo: list records for owner_id
    Repo-->>Conflict: owned appointments and tasks
    Conflict-->>Service: conflict list
    alt Conflict exists and no override
        Service-->>Controller: SaveDecision(record=None, conflicts)
        Controller-->>View: Show warning; preserve form values
        User->>View: Confirm Save anyway
        View->>Controller: POST form + override=true
        Controller->>Service: repeat validation and conflict check
    end
    Service->>Repo: insert/update with owner_id scope
    Repo-->>Service: persisted entity
    Service-->>Controller: SaveDecision(record=entity)
    Controller-->>View: Show confirmation and updated list
```

## Scheduling ownership boundary

All appointment/task repository methods require `owner_id`. `find_by_id`, `update` and `delete` use both the record identifier and owner identifier in SQL predicates. The service receives the authenticated owner ID from the controller; templates never supply an owner ID. A record belonging to another user therefore behaves as not found.


## Goal management and progress design (UC-08, UC-09)

```mermaid
sequenceDiagram
    actor User
    participant View as Goals View
    participant Controller as GoalController
    participant Service as GoalService
    participant Repo as GoalRepositoryPort
    User->>View: Create or edit goal
    View->>Controller: Submit title, target value/date, description
    Controller->>Service: create/update(owner_id, goal data)
    Service->>Service: Validate title and target requirements
    Service->>Repo: add/update(goal, owner_id)
    Repo-->>Service: Persisted goal
    Service-->>Controller: Goal
    Controller-->>View: Updated goal list
    User->>View: Record progress increment
    View->>Controller: POST amount
    Controller->>Service: add_progress(owner_id, goal_id, amount)
    Service->>Service: Validate numeric increment and target boundary
    Service->>Repo: Atomically update goal + insert GoalProgress
    alt Progress reaches 100%
        Service-->>Controller: PendingCompletion + percentage
        Controller-->>View: Ask user to confirm completion
        User->>View: Confirm or keep active
        View->>Controller: Resolve completion decision
        Controller->>Service: resolve_completion(owner_id, goal_id, decision)
        Service->>Repo: Update status
    else Progress below 100%
        Service-->>Controller: Updated percentage
        Controller-->>View: Display progress and history
    end
```

### Goal repository and transaction boundary

`GoalService` depends on `GoalRepositoryPort`, never on SQLite. `SQLiteGoalRepository.record_progress()` updates the current progress/status and inserts the corresponding `GoalProgress` history record in one database transaction. A failed history insert rolls back the progress total as well. Every lookup/history operation includes `owner_id`; a goal identifier alone is never authorization. Deleting a goal uses SQLite `ON DELETE CASCADE` to permanently delete its progress history.

### Goal lifecycle state transitions

```mermaid
stateDiagram-v2
    [*] --> Active: Goal created
    Active --> PendingCompletion: Progress reaches 100%
    PendingCompletion --> Completed: User confirms
    PendingCompletion --> Active: User declines / needs more work
    Active --> [*]: Goal deleted
    PendingCompletion --> [*]: Goal deleted
    Completed --> [*]: Goal deleted
```


## Event and notification use-case flow (UC-10, UC-11)

```mermaid
sequenceDiagram
    actor User
    participant View as Events View
    participant Controller as EventController
    participant Service as EventService
    participant EventRepo as SQLiteEventRepository
    participant Scheduler as LocalTimeScheduler
    participant NotificationRepo as SQLiteNotificationRepository
    User->>View: Create or edit event + one reminder offset
    View->>Controller: POST event and browser UTC offset
    Controller->>Service: create/update(owner_id, event data)
    Service->>Service: Validate title, device-local date-time and offset
    Service->>EventRepo: Persist event + replace reminder atomically
    EventRepo-->>Service: Saved event
    Service-->>Controller: Event + past-date warning (if applicable)
    Controller-->>View: Show event list / warning
    loop Every 2 seconds while local server runs
        Scheduler->>NotificationRepo: claim_due(now)
        NotificationRepo-->>Scheduler: Newly fired reminders (once only)
    end
    User->>View: Open app / notification polling runs
    View->>Controller: GET pending reminders
    Controller->>NotificationRepo: list_unread_for_owner(owner_id)
    NotificationRepo-->>Controller: Owned fired reminders
    Controller-->>View: Render in-app banner / optional browser notification
    View->>Controller: POST acknowledge(notification_id)
    Controller->>NotificationRepo: mark_read(owner_id, id)
```

### Reminder persistence and lifecycle

- A reminder is scheduled at `event_datetime - offset`. A None choice stores no active reminder.
- Event edit cancels previous Scheduled rows and inserts at most one replacement Scheduled row. Removing the reminder cancels the pending row.
- The scheduler claims only rows still in Scheduled state and changes them to Fired once; this prevents duplicate delivery from concurrent scheduler ticks.
- Fired reminders remain unread until the authenticated owner acknowledges them. Every pending-list and acknowledgement operation scopes by owner ID.
- Event deletion cascades to notification rows.
- The local scheduler is started by `run.py`, and due reminders are also caught up on application requests. Browser notifications are best-effort while a page is open; guaranteed delivery with the browser and Python process both stopped requires a native background adapter and is not represented as implemented in this web prototype.

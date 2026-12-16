# Refined design — Personal Assistant Application

## Architectural overview

```mermaid
flowchart TB
  V[View: HTML / CSS / JavaScript] <--> C[Controllers: Flask endpoints]
  C --> S[Application Services]
  S --> RP[Repository Ports]
  RP -. implemented by .-> R[SQLite Repositories]
  R --> DB[(Local SQLite database)]
  S --> NP[Notification Port]
  NP -. platform adapter later .-> DN[Device / in-app notification adapter]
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

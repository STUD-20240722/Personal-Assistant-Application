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

## Finance domain and service design (Stage 6)

```mermaid
classDiagram
    class User {
      +UUID id
      +String email
      +String displayName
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
    class BudgetAlert {
      +UUID id
      +Date periodStart
      +Date periodEnd
      +BudgetAlertType alertType
      +DateTime createdAt
    }
    User "1" --> "0..*" Budget : owns
    User "1" --> "0..*" Expense : owns
    User "1" --> "0..*" BudgetAlert : receives
    Budget "1" --> "0..*" BudgetAlert : has period alert history
    note for Expense "No Budget FK: deleting a budget retains its expenses as unbudgeted records"
```

### Finance sequence — record an expense and evaluate budgets

```mermaid
sequenceDiagram
    actor User
    participant View as Expenses View
    participant Controller as FinanceController
    participant ExpenseService
    participant ExpenseRepo as SQLiteExpenseRepository
    participant BudgetService
    participant BudgetRepo as SQLiteBudgetRepository
    User->>View: Enter amount, date, category
    View->>Controller: POST /finance/expenses
    Controller->>ExpenseService: create(owner_id, expense fields)
    ExpenseService->>ExpenseService: Validate positive finite Decimal and required fields
    ExpenseService->>ExpenseRepo: add(expense)
    ExpenseRepo-->>ExpenseService: persisted expense
    ExpenseService->>BudgetService: evaluate_for_owner(owner_id)
    BudgetService->>BudgetRepo: list_for_owner(owner_id)
    loop Each owner's budget
      BudgetService->>ExpenseRepo: total_for_budget(owner_id, budget)
      ExpenseRepo-->>BudgetService: Decimal total
      alt Total >= budget amount (AT-21 boundary)
        BudgetService->>BudgetRepo: add_alert_if_missing(OverBudget)
      else Total >= alert threshold
        BudgetService->>BudgetRepo: add_alert_if_missing(Threshold)
      end
    end
    BudgetService-->>ExpenseService: newly generated alerts
    ExpenseService-->>Controller: expense + alerts
    Controller-->>View: Save confirmation and alert banner
```

### SOLID application in finance

- **Single Responsibility:** `BudgetService` handles budget lifecycle/status/alerts; `ExpenseService` handles expense CRUD; repositories only persist data; the controller only handles HTTP.
- **Open/Closed:** alert delivery and optional future provider integrations remain behind ports; the finance rules do not depend on a bank or cloud service.
- **Liskov Substitution:** repositories implement the corresponding abstract contracts and can be replaced with test doubles without changing services.
- **Interface Segregation:** budget and expense persistence use separate repository contracts.
- **Dependency Inversion:** services receive repository ports; the application factory injects SQLite implementations.

### Budget state/alert transitions

- `Active` becomes `ThresholdReached` once spending reaches the configured threshold.
- A later transition to the budget limit creates `OverBudget`; if both conditions are crossed in one expense mutation, only `OverBudget` is emitted.
- Once an alert exists, expense edits/deletions do not clear alert history. Editing the budget resets its alert state and period-specific alert rows, as specified by BR-11.
- Deleting a budget deletes its own alert rows but not associated expenses.

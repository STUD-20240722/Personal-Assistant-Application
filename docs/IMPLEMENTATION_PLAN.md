# Implementation sequence and acceptance-test traceability

| Stage | Scope | Primary tests |
|---|---|---|
| 1 | Architecture, domain classes, SQLite schema, account/profile/security foundation | AT-01–AT-05, AT-24 foundation |
| 2 | Complete account ownership guard and profile/security hardening | AT-01–AT-05 |
| 3 | Appointment/task CRUD, filters and conflict detection | AT-06–AT-12 |
| 4 | Goal CRUD, progress history, percentage and completion prompt | AT-13–AT-14 |
| 5 | Event CRUD, single reminder offset and local notification adapter | AT-15–AT-16 |
| 6 | Budget/expense CRUD, recalculation, alert precedence/deduplication | AT-17–AT-21 |
| 7 | Aggregated dashboard, filtered summaries, full persistence and validation | AT-22–AT-25 |

## Refined architectural rules

- Domain entities do not open database connections or import Flask.
- Controllers translate HTTP requests into service calls; they do not implement business rules.
- Services depend on abstract repository/adapter ports.
- Repository implementations own SQL and must scope every user-owned record by `owner_id`.
- Optional online functionality is isolated behind ports and is never required by offline core operations.
- SQLite constraints duplicate important boundary validation as a second line of defense.

"""SQLite persistence adapter for budgets and their period-scoped alerts."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime
from decimal import Decimal
from uuid import uuid4

from app.domain_errors import NotFoundError, ValidationError
from app.infrastructure.database import Database
from app.models.budget import Budget
from app.models.budget_alert import BudgetAlert
from app.models.enums import BudgetAlertType
from app.repositories.finance_ports import BudgetRepositoryPort


class SQLiteBudgetRepository(BudgetRepositoryPort):
    def __init__(self, database: Database):
        self._database = database

    @staticmethod
    def _to_budget(row: sqlite3.Row | None) -> Budget | None:
        if row is None:
            return None
        return Budget(
            id=row["id"], owner_id=row["owner_id"],
            period_start=date.fromisoformat(row["period_start"]),
            period_end=date.fromisoformat(row["period_end"]),
            amount=Decimal(str(row["amount"])), category=row["category"],
            alert_threshold=int(row["alert_threshold"]),
            alert_generated=bool(row["alert_generated"]),
        )

    @staticmethod
    def _to_alert(row: sqlite3.Row | None) -> BudgetAlert | None:
        if row is None:
            return None
        return BudgetAlert(
            id=row["id"], budget_id=row["budget_id"], owner_id=row["owner_id"],
            period_start=date.fromisoformat(row["period_start"]),
            period_end=date.fromisoformat(row["period_end"]),
            alert_type=BudgetAlertType(row["alert_type"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            category=row["category"] if "category" in row.keys() else None,
        )

    @staticmethod
    def _category_key(category: str | None) -> str:
        return (category or "").strip().casefold()

    @staticmethod
    def _is_duplicate_error(exc: sqlite3.IntegrityError) -> bool:
        return "UNIQUE constraint failed: budgets.owner_id" in str(exc)

    def list_owner_ids(self) -> list[str]:
        with self._database.connection() as connection:
            rows = connection.execute(
                "SELECT DISTINCT owner_id FROM budgets ORDER BY owner_id"
            ).fetchall()
        return [row["owner_id"] for row in rows]

    def add(self, budget: Budget) -> Budget:
        try:
            with self._database.connection() as connection:
                connection.execute(
                    """INSERT INTO budgets
                       (id, owner_id, period_start, period_end, category, category_key,
                        amount, alert_threshold, alert_generated)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                    (
                        budget.id, budget.owner_id, budget.period_start.isoformat(),
                        budget.period_end.isoformat(), budget.category,
                        self._category_key(budget.category), str(budget.amount),
                        budget.alert_threshold,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            if self._is_duplicate_error(exc):
                raise ValidationError(
                    "An active budget already exists for this period and category.", "category"
                ) from exc
            raise
        return budget

    def find_by_id(self, owner_id: str, budget_id: str) -> Budget | None:
        with self._database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM budgets WHERE id = ? AND owner_id = ?",
                (budget_id, owner_id),
            ).fetchone()
        return self._to_budget(row)

    def list_for_owner(self, owner_id: str) -> list[Budget]:
        with self._database.connection() as connection:
            rows = connection.execute(
                """SELECT * FROM budgets WHERE owner_id = ?
                   ORDER BY period_start DESC, period_end DESC, category_key""",
                (owner_id,),
            ).fetchall()
        return [self._to_budget(row) for row in rows if row is not None]

    def update(self, budget: Budget) -> Budget:
        try:
            with self._database.connection() as connection:
                cursor = connection.execute(
                    """UPDATE budgets SET period_start = ?, period_end = ?, category = ?,
                       category_key = ?, amount = ?, alert_threshold = ?, alert_generated = 0
                       WHERE id = ? AND owner_id = ?""",
                    (
                        budget.period_start.isoformat(), budget.period_end.isoformat(),
                        budget.category, self._category_key(budget.category),
                        str(budget.amount), budget.alert_threshold,
                        budget.id, budget.owner_id,
                    ),
                )
                if cursor.rowcount != 1:
                    raise NotFoundError("Budget was not found.")
                # BR-11: editing a budget resets the alert state for its current period.
                connection.execute("DELETE FROM budget_alerts WHERE budget_id = ?", (budget.id,))
        except sqlite3.IntegrityError as exc:
            if self._is_duplicate_error(exc):
                raise ValidationError(
                    "An active budget already exists for this period and category.", "category"
                ) from exc
            raise
        return budget

    def delete(self, owner_id: str, budget_id: str) -> None:
        with self._database.connection() as connection:
            cursor = connection.execute(
                "DELETE FROM budgets WHERE id = ? AND owner_id = ?", (budget_id, owner_id)
            )
            if cursor.rowcount != 1:
                raise NotFoundError("Budget was not found.")
        # Expenses are intentionally not linked by budget_id and therefore remain.

    def has_alert(self, owner_id: str, budget_id: str, alert_type: BudgetAlertType) -> bool:
        with self._database.connection() as connection:
            row = connection.execute(
                """SELECT 1 FROM budget_alerts
                   WHERE owner_id = ? AND budget_id = ? AND alert_type = ? LIMIT 1""",
                (owner_id, budget_id, alert_type.value),
            ).fetchone()
        return row is not None

    def add_alert_if_missing(
        self, budget: Budget, alert_type: BudgetAlertType, created_at: datetime
    ) -> BudgetAlert | None:
        alert_id = str(uuid4())
        with self._database.connection() as connection:
            cursor = connection.execute(
                """INSERT OR IGNORE INTO budget_alerts
                   (id, budget_id, owner_id, period_start, period_end, alert_type, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    alert_id, budget.id, budget.owner_id,
                    budget.period_start.isoformat(), budget.period_end.isoformat(),
                    alert_type.value, created_at.isoformat(timespec="seconds"),
                ),
            )
            if cursor.rowcount != 1:
                return None
            connection.execute(
                "UPDATE budgets SET alert_generated = 1 WHERE id = ? AND owner_id = ?",
                (budget.id, budget.owner_id),
            )
            row = connection.execute(
                """SELECT a.*, b.category FROM budget_alerts a
                   JOIN budgets b ON b.id = a.budget_id
                   WHERE a.id = ? AND a.owner_id = ?""",
                (alert_id, budget.owner_id),
            ).fetchone()
        return self._to_alert(row)

    def list_alerts_for_owner(self, owner_id: str) -> list[BudgetAlert]:
        with self._database.connection() as connection:
            rows = connection.execute(
                """SELECT a.*, b.category FROM budget_alerts a
                   JOIN budgets b ON b.id = a.budget_id
                   WHERE a.owner_id = ? ORDER BY a.created_at DESC""",
                (owner_id,),
            ).fetchall()
        return [self._to_alert(row) for row in rows if row is not None]

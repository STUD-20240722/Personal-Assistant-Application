"""SQLite persistence adapter for expenses. Expenses are independent of budgets."""

from __future__ import annotations

import sqlite3
from datetime import date
from decimal import Decimal

from app.domain_errors import NotFoundError
from app.infrastructure.database import Database
from app.models.budget import Budget
from app.models.expense import Expense
from app.repositories.finance_ports import ExpenseRepositoryPort


class SQLiteExpenseRepository(ExpenseRepositoryPort):
    def __init__(self, database: Database):
        self._database = database

    @staticmethod
    def _to_expense(row: sqlite3.Row | None) -> Expense | None:
        if row is None:
            return None
        return Expense(
            id=row["id"], owner_id=row["owner_id"], amount=Decimal(str(row["amount"])),
            expense_date=date.fromisoformat(row["expense_date"]),
            category=row["category"], description=row["description"],
        )

    def add(self, expense: Expense) -> Expense:
        with self._database.connection() as connection:
            connection.execute(
                """INSERT INTO expenses (id, owner_id, amount, expense_date, category, description)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    expense.id, expense.owner_id, str(expense.amount),
                    expense.expense_date.isoformat(), expense.category, expense.description,
                ),
            )
        return expense

    def find_by_id(self, owner_id: str, expense_id: str) -> Expense | None:
        with self._database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM expenses WHERE id = ? AND owner_id = ?",
                (expense_id, owner_id),
            ).fetchone()
        return self._to_expense(row)

    def list_for_owner(
        self, owner_id: str, start_date: date | None = None,
        end_date: date | None = None, category: str | None = None,
    ) -> list[Expense]:
        clauses = ["owner_id = ?"]
        params: list[object] = [owner_id]
        if start_date is not None:
            clauses.append("expense_date >= ?")
            params.append(start_date.isoformat())
        if end_date is not None:
            clauses.append("expense_date <= ?")
            params.append(end_date.isoformat())
        if category:
            clauses.append("category = ? COLLATE NOCASE")
            params.append(category.strip())
        with self._database.connection() as connection:
            rows = connection.execute(
                f"SELECT * FROM expenses WHERE {' AND '.join(clauses)} ORDER BY expense_date DESC, rowid DESC",
                params,
            ).fetchall()
        return [self._to_expense(row) for row in rows if row is not None]

    def update(self, expense: Expense) -> Expense:
        with self._database.connection() as connection:
            cursor = connection.execute(
                """UPDATE expenses SET amount = ?, expense_date = ?, category = ?, description = ?
                   WHERE id = ? AND owner_id = ?""",
                (
                    str(expense.amount), expense.expense_date.isoformat(),
                    expense.category, expense.description, expense.id, expense.owner_id,
                ),
            )
            if cursor.rowcount != 1:
                raise NotFoundError("Expense was not found.")
        return expense

    def delete(self, owner_id: str, expense_id: str) -> None:
        with self._database.connection() as connection:
            cursor = connection.execute(
                "DELETE FROM expenses WHERE id = ? AND owner_id = ?", (expense_id, owner_id)
            )
            if cursor.rowcount != 1:
                raise NotFoundError("Expense was not found.")

    def total_for_budget(self, owner_id: str, budget: Budget) -> Decimal:
        return self.total_for_period(
            owner_id, budget.period_start, budget.period_end, budget.category
        )

    def total_for_period(
        self, owner_id: str, start_date: date, end_date: date,
        category: str | None = None,
    ) -> Decimal:
        sql = """SELECT amount FROM expenses
                 WHERE owner_id = ? AND expense_date >= ? AND expense_date <= ?"""
        params: list[object] = [owner_id, start_date.isoformat(), end_date.isoformat()]
        if category:
            sql += " AND category = ? COLLATE NOCASE"
            params.append(category.strip())
        with self._database.connection() as connection:
            rows = connection.execute(sql, params).fetchall()
        # Sum individual values with Decimal rather than SQLite floating-point SUM.
        return sum((Decimal(str(row["amount"])) for row in rows), Decimal("0"))

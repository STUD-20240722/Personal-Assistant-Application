"""SQLite goal persistence; every operation is scoped to the authenticated owner."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime
from decimal import Decimal

from app.domain_errors import NotFoundError
from app.infrastructure.database import Database
from app.models.enums import GoalStatus
from app.models.goal import Goal
from app.models.goal_progress import GoalProgress
from app.repositories.ports import GoalRepositoryPort


class SQLiteGoalRepository(GoalRepositoryPort):
    def __init__(self, database: Database):
        self._database = database

    @staticmethod
    def _decimal(value) -> Decimal | None:
        return None if value is None else Decimal(str(value))

    @classmethod
    def _to_goal(cls, row: sqlite3.Row | None) -> Goal | None:
        if row is None:
            return None
        return Goal(
            id=row["id"],
            owner_id=row["owner_id"],
            title=row["title"],
            target_value=cls._decimal(row["target_value"]),
            target_date=date.fromisoformat(row["target_date"]) if row["target_date"] else None,
            current_progress=cls._decimal(row["current_progress"]) or Decimal("0"),
            description=row["description"],
            status=GoalStatus(row["status"]),
            start_date=date.fromisoformat(row["start_date"]),
            completion_prompt_dismissed=bool(row["completion_prompt_dismissed"]),
        )

    @staticmethod
    def _to_progress(row: sqlite3.Row) -> GoalProgress:
        return GoalProgress(
            id=row["id"],
            goal_id=row["goal_id"],
            owner_id=row["owner_id"],
            amount=Decimal(str(row["amount"])),
            recorded_at=datetime.fromisoformat(row["recorded_at"]),
        )

    def add(self, goal: Goal) -> Goal:
        with self._database.connection() as connection:
            connection.execute(
                """INSERT INTO goals
                   (id, owner_id, title, target_value, target_date, start_date,
                    current_progress, description, status, completion_prompt_dismissed)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    goal.id, goal.owner_id, goal.title,
                    str(goal.target_value) if goal.target_value is not None else None,
                    goal.target_date.isoformat() if goal.target_date else None,
                    goal.start_date.isoformat(), str(goal.current_progress),
                    goal.description, goal.status.value, int(goal.completion_prompt_dismissed),
                ),
            )
        return goal

    def find_by_id(self, owner_id: str, goal_id: str) -> Goal | None:
        with self._database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM goals WHERE id = ? AND owner_id = ?",
                (goal_id, owner_id),
            ).fetchone()
        return self._to_goal(row)

    def list_for_owner(self, owner_id: str) -> list[Goal]:
        with self._database.connection() as connection:
            rows = connection.execute(
                """SELECT * FROM goals WHERE owner_id = ?
                   ORDER BY CASE status WHEN 'PendingCompletion' THEN 0
                                        WHEN 'Active' THEN 1 ELSE 2 END,
                            title COLLATE NOCASE""",
                (owner_id,),
            ).fetchall()
        return [self._to_goal(row) for row in rows if row is not None]

    def update(self, goal: Goal) -> Goal:
        with self._database.connection() as connection:
            cursor = connection.execute(
                """UPDATE goals SET title = ?, target_value = ?, target_date = ?,
                   start_date = ?, current_progress = ?, description = ?, status = ?,
                   completion_prompt_dismissed = ?
                   WHERE id = ? AND owner_id = ?""",
                (
                    goal.title,
                    str(goal.target_value) if goal.target_value is not None else None,
                    goal.target_date.isoformat() if goal.target_date else None,
                    goal.start_date.isoformat(), str(goal.current_progress),
                    goal.description, goal.status.value, int(goal.completion_prompt_dismissed),
                    goal.id, goal.owner_id,
                ),
            )
            if cursor.rowcount != 1:
                raise NotFoundError("Goal was not found.")
        return goal

    def delete(self, owner_id: str, goal_id: str) -> None:
        with self._database.connection() as connection:
            cursor = connection.execute(
                "DELETE FROM goals WHERE id = ? AND owner_id = ?",
                (goal_id, owner_id),
            )
            if cursor.rowcount != 1:
                raise NotFoundError("Goal was not found.")
            # goal_progress is removed by the schema's ON DELETE CASCADE rule.

    def record_progress(self, goal: Goal, progress: GoalProgress) -> Goal:
        """Persist the updated aggregate and its history row atomically."""
        with self._database.connection() as connection:
            cursor = connection.execute(
                """UPDATE goals SET current_progress = ?, status = ?,
                   completion_prompt_dismissed = ? WHERE id = ? AND owner_id = ?""",
                (str(goal.current_progress), goal.status.value, int(goal.completion_prompt_dismissed),
                 goal.id, goal.owner_id),
            )
            if cursor.rowcount != 1:
                raise NotFoundError("Goal was not found.")
            connection.execute(
                """INSERT INTO goal_progress (id, goal_id, owner_id, amount, recorded_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    progress.id, progress.goal_id, progress.owner_id,
                    str(progress.amount), progress.recorded_at.isoformat(timespec="seconds"),
                ),
            )
        return goal

    def list_progress(self, owner_id: str, goal_id: str) -> list[GoalProgress]:
        # Confirm ownership before returning history, including for empty histories.
        if self.find_by_id(owner_id, goal_id) is None:
            raise NotFoundError("Goal was not found.")
        with self._database.connection() as connection:
            rows = connection.execute(
                """SELECT * FROM goal_progress
                   WHERE owner_id = ? AND goal_id = ? ORDER BY recorded_at DESC, id DESC""",
                (owner_id, goal_id),
            ).fetchall()
        return [self._to_progress(row) for row in rows]

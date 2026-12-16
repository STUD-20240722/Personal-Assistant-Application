"""SQLite task persistence with mandatory record-owner scoping."""

import sqlite3

from app.domain_errors import NotFoundError
from app.infrastructure.database import Database
from app.infrastructure.time_utils import parse_device_datetime, serialize_device_datetime
from app.models.enums import TaskPriority, TaskStatus
from app.models.task import Task
from app.repositories.ports import TaskRepositoryPort


class SQLiteTaskRepository(TaskRepositoryPort):
    def __init__(self, database: Database):
        self._database = database

    @staticmethod
    def _to_task(row: sqlite3.Row | None) -> Task | None:
        if row is None:
            return None
        return Task(
            id=row["id"],
            owner_id=row["owner_id"],
            title=row["title"],
            due_date=parse_device_datetime(row["due_date"]),
            priority=TaskPriority(row["priority"]),
            status=TaskStatus(row["status"]),
        )

    def add(self, task: Task) -> Task:
        with self._database.connection() as connection:
            connection.execute(
                """INSERT INTO tasks (id, owner_id, title, due_date, priority, status)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    task.id,
                    task.owner_id,
                    task.title,
                    serialize_device_datetime(task.due_date),
                    task.priority.value,
                    task.status.value,
                ),
            )
        return task

    def find_by_id(self, owner_id: str, task_id: str) -> Task | None:
        with self._database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM tasks WHERE id = ? AND owner_id = ?",
                (task_id, owner_id),
            ).fetchone()
        return self._to_task(row)

    def list_for_owner(self, owner_id: str) -> list[Task]:
        with self._database.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM tasks WHERE owner_id = ?",
                (owner_id,),
            ).fetchall()
        return [self._to_task(row) for row in rows if row is not None]

    def update(self, task: Task) -> Task:
        with self._database.connection() as connection:
            cursor = connection.execute(
                """UPDATE tasks SET title = ?, due_date = ?, priority = ?, status = ?
                   WHERE id = ? AND owner_id = ?""",
                (
                    task.title,
                    serialize_device_datetime(task.due_date),
                    task.priority.value,
                    task.status.value,
                    task.id,
                    task.owner_id,
                ),
            )
            if cursor.rowcount != 1:
                raise NotFoundError("Task was not found.")
        return task

    def delete(self, owner_id: str, task_id: str) -> None:
        with self._database.connection() as connection:
            cursor = connection.execute(
                "DELETE FROM tasks WHERE id = ? AND owner_id = ?",
                (task_id, owner_id),
            )
            if cursor.rowcount != 1:
                raise NotFoundError("Task was not found.")

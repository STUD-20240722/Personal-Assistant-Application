"""Small SQLite database adapter; keeps persistence outside domain models."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator


class Database:
    def __init__(self, database_path: str | Path):
        self.path = str(database_path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self, schema_path: str | Path | None = None) -> None:
        if schema_path is None:
            schema_path = Path(__file__).with_name("schema.sql")
        sql = Path(schema_path).read_text(encoding="utf-8")
        with self.connection() as connection:
            connection.executescript(sql)
            # Lightweight forward-only migration for users who created the Stage 1/3 DB.
            goal_columns = {row["name"] for row in connection.execute("PRAGMA table_info(goals)")}
            if "completion_prompt_dismissed" not in goal_columns:
                connection.execute(
                    "ALTER TABLE goals ADD COLUMN completion_prompt_dismissed INTEGER NOT NULL DEFAULT 0"
                )
            notification_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(notifications)")
            }
            if "read_at" not in notification_columns:
                connection.execute("ALTER TABLE notifications ADD COLUMN read_at TEXT")

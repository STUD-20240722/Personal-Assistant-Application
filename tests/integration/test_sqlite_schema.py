from datetime import datetime, timezone
import sqlite3

import pytest

from app.infrastructure.database import Database


def test_schema_enforces_foreign_keys_and_goal_progress_cascade(tmp_path):
    database = Database(tmp_path / "schema.db")
    database.initialize()
    with database.connection() as con:
        con.execute(
            "INSERT INTO users VALUES (?, ?, ?, ?, ?, ?)",
            ("u1", "u@example.com", "hashed", "User", "2026-12-15T00:00:00+00:00", "2026-12-15T00:00:00+00:00"),
        )
        con.execute(
            "INSERT INTO goals (id, owner_id, title, target_value, start_date, current_progress, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("g1", "u1", "Goal", 100, "2026-12-15", 10, "Active"),
        )
        con.execute(
            "INSERT INTO goal_progress VALUES (?, ?, ?, ?, ?)",
            ("p1", "g1", "u1", 10, "2026-12-15T10:00:00+00:00"),
        )
        con.execute("DELETE FROM goals WHERE id = ?", ("g1",))
        count = con.execute("SELECT COUNT(*) FROM goal_progress WHERE goal_id = 'g1'").fetchone()[0]
    assert count == 0


def test_budget_deletion_does_not_delete_expenses(tmp_path):
    database = Database(tmp_path / "budget.db")
    database.initialize()
    with database.connection() as con:
        con.execute(
            "INSERT INTO users VALUES (?, ?, ?, ?, ?, ?)",
            ("u1", "u@example.com", "hashed", "User", "2026-12-15T00:00:00+00:00", "2026-12-15T00:00:00+00:00"),
        )
        con.execute(
            "INSERT INTO budgets (id, owner_id, period_start, period_end, category_key, amount) VALUES (?, ?, ?, ?, ?, ?)",
            ("b1", "u1", "2026-12-01", "2026-12-31", "", 1000),
        )
        con.execute(
            "INSERT INTO expenses VALUES (?, ?, ?, ?, ?, ?)",
            ("x1", "u1", 50, "2026-12-15", "Food", "Lunch"),
        )
        con.execute("DELETE FROM budgets WHERE id = 'b1'")
        remaining = con.execute("SELECT COUNT(*) FROM expenses WHERE id = 'x1'").fetchone()[0]
    assert remaining == 1


def test_budget_unique_period_and_category_constraint(tmp_path):
    database = Database(tmp_path / "unique-budget.db")
    database.initialize()
    with database.connection() as con:
        con.execute(
            "INSERT INTO users VALUES (?, ?, ?, ?, ?, ?)",
            ("u1", "u@example.com", "hashed", "User", "2026-12-15T00:00:00+00:00", "2026-12-15T00:00:00+00:00"),
        )
        values = ("b1", "u1", "2026-12-01", "2026-12-31", "Food", "Food", 1000, 80, 0)
        con.execute(
            "INSERT INTO budgets (id, owner_id, period_start, period_end, category, category_key, amount, alert_threshold, alert_generated) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            values,
        )
        with pytest.raises(sqlite3.IntegrityError):
            con.execute(
                "INSERT INTO budgets (id, owner_id, period_start, period_end, category, category_key, amount, alert_threshold, alert_generated) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ("b2", "u1", "2026-12-01", "2026-12-31", "Food", "Food", 900, 80, 0),
            )


def test_database_initialization_migrates_existing_goals_table(tmp_path):
    """A user with a Stage 1/3 database receives the new internal goal flag."""
    path = tmp_path / "legacy-goals.db"
    with sqlite3.connect(path) as connection:
        connection.execute("""CREATE TABLE users (
            id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
            display_name TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        )""")
        connection.execute("""CREATE TABLE goals (
            id TEXT PRIMARY KEY, owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title TEXT NOT NULL, target_value NUMERIC, target_date TEXT, start_date TEXT NOT NULL,
            current_progress NUMERIC NOT NULL DEFAULT 0, description TEXT,
            status TEXT NOT NULL
        )""")

    Database(path).initialize()

    with sqlite3.connect(path) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(goals)")}
    assert "completion_prompt_dismissed" in columns

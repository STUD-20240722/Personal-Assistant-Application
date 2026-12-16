"""SQLite implementation of the user repository port."""

import sqlite3

from app.domain_errors import DuplicateEmailError, NotFoundError
from app.infrastructure.database import Database
from app.models.user import User
from app.repositories.ports import UserRepositoryPort


class SQLiteUserRepository(UserRepositoryPort):
    def __init__(self, database: Database):
        self._database = database

    @staticmethod
    def _to_user(row: sqlite3.Row | None) -> User | None:
        if row is None:
            return None
        return User(
            id=row["id"],
            email=row["email"],
            password_hash=row["password_hash"],
            display_name=row["display_name"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def find_by_email(self, email: str) -> User | None:
        with self._database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE email = ? COLLATE NOCASE",
                (email.strip().casefold(),),
            ).fetchone()
        return self._to_user(row)

    def find_by_id(self, user_id: str) -> User | None:
        with self._database.connection() as connection:
            row = connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return self._to_user(row)

    def add(self, user: User) -> User:
        try:
            with self._database.connection() as connection:
                connection.execute(
                    """INSERT INTO users (id, email, password_hash, display_name, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (user.id, user.email, user.password_hash, user.display_name,
                     user.created_at, user.updated_at),
                )
        except sqlite3.IntegrityError as exc:
            if "users.email" in str(exc).lower() or "unique constraint failed: users.email" in str(exc).lower():
                raise DuplicateEmailError("An account with this email already exists.") from exc
            raise
        return user

    def update_profile(self, user_id: str, display_name: str, updated_at: str) -> User:
        with self._database.connection() as connection:
            cursor = connection.execute(
                "UPDATE users SET display_name = ?, updated_at = ? WHERE id = ?",
                (display_name, updated_at, user_id),
            )
            if cursor.rowcount != 1:
                raise NotFoundError("User account was not found.")
            row = connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        user = self._to_user(row)
        assert user is not None
        return user

    def update_password_hash(self, user_id: str, password_hash: str, updated_at: str) -> None:
        with self._database.connection() as connection:
            cursor = connection.execute(
                "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                (password_hash, updated_at, user_id),
            )
            if cursor.rowcount != 1:
                raise NotFoundError("User account was not found.")

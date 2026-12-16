from pathlib import Path

import pytest

from app.infrastructure.database import Database
from app.infrastructure.password_hasher import PBKDF2PasswordHasher
from app.repositories.sqlite_user_repository import SQLiteUserRepository
from app.services.auth_service import AuthService


@pytest.fixture

def auth_dependencies(tmp_path: Path):
    database = Database(tmp_path / "test_personal_assistant.db")
    database.initialize()
    users = SQLiteUserRepository(database)
    hasher = PBKDF2PasswordHasher()
    service = AuthService(users, hasher)
    return database, users, hasher, service

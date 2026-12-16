from app.infrastructure.database import Database
from app.infrastructure.password_hasher import PBKDF2PasswordHasher
from app.repositories.sqlite_user_repository import SQLiteUserRepository
from app.services.auth_service import AuthService


def test_user_record_survives_database_reopen(tmp_path):
    path = tmp_path / "persistent.db"
    first_database = Database(path)
    first_database.initialize()
    first_service = AuthService(SQLiteUserRepository(first_database), PBKDF2PasswordHasher())
    created = first_service.register("persist@example.com", "Persistent123", "Persistent User")

    reopened_database = Database(path)
    reopened_database.initialize()
    second_service = AuthService(SQLiteUserRepository(reopened_database), PBKDF2PasswordHasher())
    authenticated = second_service.authenticate("persist@example.com", "Persistent123")

    assert authenticated.id == created.id
    assert authenticated.display_name == "Persistent User"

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


@pytest.fixture
def scheduling_dependencies(tmp_path: Path):
    from app.repositories.sqlite_appointment_repository import SQLiteAppointmentRepository
    from app.repositories.sqlite_task_repository import SQLiteTaskRepository
    from app.services.conflict_service import ConflictService
    from app.services.scheduling_service import AppointmentService, TaskService

    database = Database(tmp_path / "test_scheduling.db")
    database.initialize()
    users = SQLiteUserRepository(database)
    hasher = PBKDF2PasswordHasher()
    auth = AuthService(users, hasher)
    appointments = SQLiteAppointmentRepository(database)
    tasks = SQLiteTaskRepository(database)
    conflicts = ConflictService(appointments, tasks)
    return {
        "database": database,
        "users": users,
        "auth": auth,
        "appointment_repository": appointments,
        "task_repository": tasks,
        "appointments": AppointmentService(appointments, conflicts),
        "tasks": TaskService(tasks, conflicts),
    }

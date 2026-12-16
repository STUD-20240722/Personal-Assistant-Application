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


@pytest.fixture
def goal_dependencies(tmp_path: Path):
    from app.repositories.sqlite_goal_repository import SQLiteGoalRepository
    from app.services.goal_service import GoalService

    database = Database(tmp_path / "test_goals.db")
    database.initialize()
    users = SQLiteUserRepository(database)
    hasher = PBKDF2PasswordHasher()
    auth = AuthService(users, hasher)
    owner = auth.register("goal-owner@example.com", "GoalOwner123", "Goal Owner")
    other = auth.register("other-owner@example.com", "OtherOwner123", "Other Owner")
    repository = SQLiteGoalRepository(database)
    service = GoalService(repository)
    return {
        "database": database, "users": users, "auth": auth, "owner": owner,
        "other": other, "repository": repository, "service": service,
    }


@pytest.fixture
def finance_dependencies(tmp_path: Path):
    from app.repositories.sqlite_budget_repository import SQLiteBudgetRepository
    from app.repositories.sqlite_expense_repository import SQLiteExpenseRepository
    from app.services.budget_service import BudgetService
    from app.services.expense_service import ExpenseService

    database = Database(tmp_path / "test_finance.db")
    database.initialize()
    users = SQLiteUserRepository(database)
    auth = AuthService(users, PBKDF2PasswordHasher())
    owner = auth.register("finance-owner@example.com", "FinanceOwner123", "Finance Owner")
    other = auth.register("finance-other@example.com", "FinanceOther123", "Finance Other")
    budget_repository = SQLiteBudgetRepository(database)
    expense_repository = SQLiteExpenseRepository(database)
    budget_service = BudgetService(budget_repository, expense_repository)
    expense_service = ExpenseService(expense_repository, budget_service)
    return {
        "database": database, "auth": auth, "owner": owner, "other": other,
        "budget_repository": budget_repository, "expense_repository": expense_repository,
        "budgets": budget_service, "expenses": expense_service,
    }

@pytest.fixture
def overview_dependencies(tmp_path: Path):
    """All module services needed by the UC-17 dashboard and UC-18 summaries."""
    from app.repositories.sqlite_appointment_repository import SQLiteAppointmentRepository
    from app.repositories.sqlite_task_repository import SQLiteTaskRepository
    from app.repositories.sqlite_goal_repository import SQLiteGoalRepository
    from app.repositories.sqlite_event_repository import SQLiteEventRepository
    from app.repositories.sqlite_budget_repository import SQLiteBudgetRepository
    from app.repositories.sqlite_expense_repository import SQLiteExpenseRepository
    from app.services.conflict_service import ConflictService
    from app.services.scheduling_service import AppointmentService, TaskService
    from app.services.goal_service import GoalService
    from app.services.event_service import EventService
    from app.services.budget_service import BudgetService
    from app.services.expense_service import ExpenseService
    from app.services.dashboard_service import DashboardService
    from app.services.summary_service import SummaryService

    database = Database(tmp_path / "test_overview.db")
    database.initialize()
    users = SQLiteUserRepository(database)
    auth = AuthService(users, PBKDF2PasswordHasher())
    owner = auth.register("overview-owner@example.com", "OverviewOwner123", "Overview Owner")
    other = auth.register("overview-other@example.com", "OverviewOther123", "Overview Other")

    appointment_repo = SQLiteAppointmentRepository(database)
    task_repo = SQLiteTaskRepository(database)
    conflict_service = ConflictService(appointment_repo, task_repo)
    appointments = AppointmentService(appointment_repo, conflict_service)
    tasks = TaskService(task_repo, conflict_service)
    goals = GoalService(SQLiteGoalRepository(database))
    events = EventService(SQLiteEventRepository(database))
    budget_repo = SQLiteBudgetRepository(database)
    expense_repo = SQLiteExpenseRepository(database)
    budgets = BudgetService(budget_repo, expense_repo)
    expenses = ExpenseService(expense_repo, budgets)

    dashboard = DashboardService(appointments, tasks, goals, events, budgets)
    summaries = SummaryService(expenses, goals, tasks)
    return {
        "database": database, "auth": auth, "owner": owner, "other": other,
        "appointments": appointments, "tasks": tasks, "goals": goals,
        "events": events, "budgets": budgets, "expenses": expenses,
        "dashboard": dashboard, "summaries": summaries,
    }

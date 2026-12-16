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


def test_appointment_and_task_records_survive_database_reopen(tmp_path):
    from datetime import datetime, timezone, timedelta

    from app.repositories.sqlite_appointment_repository import SQLiteAppointmentRepository
    from app.repositories.sqlite_task_repository import SQLiteTaskRepository
    from app.services.conflict_service import ConflictService
    from app.services.scheduling_service import AppointmentService, TaskService

    path = tmp_path / "scheduling-persistence.db"
    first_database = Database(path)
    first_database.initialize()
    users = SQLiteUserRepository(first_database)
    auth = AuthService(users, PBKDF2PasswordHasher())
    user = auth.register("schedule-persist@example.com", "Persistent123", "Persist User")
    appointment_repository = SQLiteAppointmentRepository(first_database)
    task_repository = SQLiteTaskRepository(first_database)
    conflict = ConflictService(appointment_repository, task_repository)
    appointments = AppointmentService(appointment_repository, conflict)
    tasks = TaskService(task_repository, conflict)
    device_tz = timezone(timedelta(hours=2))

    appointment = appointments.create(
        user.id, "Persistent appointment",
        datetime(2026, 12, 17, 10, tzinfo=device_tz),
        datetime(2026, 12, 17, 11, tzinfo=device_tz),
    ).record
    task = tasks.create(
        user.id, "Persistent task",
        datetime(2026, 12, 18, 17, tzinfo=device_tz),
        "High", "Not Started",
    ).record

    reopened = Database(path)
    reopened.initialize()
    restored_appointments = SQLiteAppointmentRepository(reopened)
    restored_tasks = SQLiteTaskRepository(reopened)

    assert restored_appointments.find_by_id(user.id, appointment.id).title == "Persistent appointment"
    assert restored_tasks.find_by_id(user.id, task.id).title == "Persistent task"


def test_goal_and_progress_history_survive_database_reopen(tmp_path):
    from app.repositories.sqlite_goal_repository import SQLiteGoalRepository
    from app.services.goal_service import GoalService

    path = tmp_path / "goal-persistence.db"
    first_database = Database(path)
    first_database.initialize()
    users = SQLiteUserRepository(first_database)
    auth = AuthService(users, PBKDF2PasswordHasher())
    user = auth.register("goal-persist@example.com", "Persistent123", "Goal Persist")
    service = GoalService(SQLiteGoalRepository(first_database))
    goal = service.create(user.id, "Read 50 books", "50", None)
    service.add_progress(user.id, goal.id, "12")

    reopened = Database(path)
    reopened.initialize()
    restored = GoalService(SQLiteGoalRepository(reopened))
    loaded_goal = restored.get(user.id, goal.id)
    history = restored.progress_history(user.id, goal.id)

    assert loaded_goal.current_progress == 12
    assert len(history) == 1
    assert history[0].amount == 12


def test_budget_expense_and_alert_survive_database_reopen(tmp_path):
    from datetime import date, datetime, timezone
    from decimal import Decimal

    from app.repositories.sqlite_budget_repository import SQLiteBudgetRepository
    from app.repositories.sqlite_expense_repository import SQLiteExpenseRepository
    from app.services.budget_service import BudgetService
    from app.services.expense_service import ExpenseService

    path = tmp_path / "finance-persistence.db"
    first_database = Database(path)
    first_database.initialize()
    users = SQLiteUserRepository(first_database)
    auth = AuthService(users, PBKDF2PasswordHasher())
    user = auth.register("finance-persist@example.com", "PersistFinance123", "Finance Persist")
    budget_repo = SQLiteBudgetRepository(first_database)
    expense_repo = SQLiteExpenseRepository(first_database)
    budget_service = BudgetService(budget_repo, expense_repo)
    expense_service = ExpenseService(expense_repo, budget_service)

    budget = budget_service.create(
        user.id, date(2026, 12, 1), date(2026, 12, 31), "1000", None, 80
    )
    result = expense_service.create(
        user.id, "1000", date(2026, 12, 15), "Food",
        now=datetime(2026, 12, 15, 12, tzinfo=timezone.utc),
    )
    assert result.alerts

    reopened = Database(path)
    reopened.initialize()
    restored_budget_repo = SQLiteBudgetRepository(reopened)
    restored_expense_repo = SQLiteExpenseRepository(reopened)
    restored_budgets = BudgetService(restored_budget_repo, restored_expense_repo)
    restored_expenses = ExpenseService(restored_expense_repo, restored_budgets)

    assert restored_budgets.status(user.id, budget.id).total_expenses == Decimal("1000")
    assert restored_budgets.status(user.id, budget.id).remaining == Decimal("0")
    assert restored_expenses.get(user.id, result.expense.id).amount == Decimal("1000")
    assert len(restored_budgets.alerts(user.id)) == 1

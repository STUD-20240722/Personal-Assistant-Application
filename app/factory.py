"""Application composition root: wires MVC, services, repositories and infrastructure."""

from flask import Flask, g, redirect, session, url_for
import logging

from config import Config
from app.controllers.auth_controller import AuthController
from app.controllers.dashboard_controller import DashboardController
from app.controllers.scheduling_controller import SchedulingController
from app.controllers.goal_controller import GoalController
from app.controllers.event_controller import EventController
from app.controllers.finance_controller import FinanceController
from app.controllers.summary_controller import SummaryController
from app.infrastructure.database import Database
from app.infrastructure.password_hasher import PBKDF2PasswordHasher
from app.repositories.sqlite_user_repository import SQLiteUserRepository
from app.repositories.sqlite_appointment_repository import SQLiteAppointmentRepository
from app.repositories.sqlite_task_repository import SQLiteTaskRepository
from app.repositories.sqlite_goal_repository import SQLiteGoalRepository
from app.repositories.sqlite_event_repository import SQLiteEventRepository
from app.repositories.sqlite_notification_repository import SQLiteNotificationRepository
from app.repositories.sqlite_budget_repository import SQLiteBudgetRepository
from app.repositories.sqlite_expense_repository import SQLiteExpenseRepository
from app.services.auth_service import AuthService
from app.services.conflict_service import ConflictService
from app.services.scheduling_service import AppointmentService, TaskService
from app.services.goal_service import GoalService
from app.services.event_service import EventService
from app.services.notification_service import NotificationService
from app.services.budget_service import BudgetService
from app.services.expense_service import ExpenseService
from app.services.dashboard_service import DashboardService
from app.services.summary_service import SummaryService
from app.infrastructure.scheduler import LocalTimeScheduler


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    database = Database(app.config["DATABASE_PATH"])
    database.initialize()
    user_repository = SQLiteUserRepository(database)
    password_hasher = PBKDF2PasswordHasher()
    auth_service = AuthService(user_repository, password_hasher)
    appointment_repository = SQLiteAppointmentRepository(database)
    task_repository = SQLiteTaskRepository(database)
    conflict_service = ConflictService(appointment_repository, task_repository)
    appointment_service = AppointmentService(appointment_repository, conflict_service)
    task_service = TaskService(task_repository, conflict_service)
    goal_repository = SQLiteGoalRepository(database)
    goal_service = GoalService(goal_repository)
    event_repository = SQLiteEventRepository(database)
    event_service = EventService(event_repository)
    notification_repository = SQLiteNotificationRepository(database)
    notification_service = NotificationService(notification_repository)
    budget_repository = SQLiteBudgetRepository(database)
    expense_repository = SQLiteExpenseRepository(database)
    budget_service = BudgetService(budget_repository, expense_repository)
    expense_service = ExpenseService(expense_repository, budget_service)
    time_scheduler = LocalTimeScheduler(notification_service, budget_service)
    dashboard_service = DashboardService(
        appointment_service, task_service, goal_service, event_service, budget_service
    )
    summary_service = SummaryService(expense_service, goal_service, task_service)

    # Explicit composition keeps concrete infrastructure details out of controllers.
    app.extensions["database"] = database
    app.extensions["user_repository"] = user_repository
    app.extensions["auth_service"] = auth_service
    app.extensions["appointment_repository"] = appointment_repository
    app.extensions["task_repository"] = task_repository
    app.extensions["appointment_service"] = appointment_service
    app.extensions["task_service"] = task_service
    app.extensions["goal_repository"] = goal_repository
    app.extensions["goal_service"] = goal_service
    app.extensions["event_repository"] = event_repository
    app.extensions["event_service"] = event_service
    app.extensions["notification_repository"] = notification_repository
    app.extensions["notification_service"] = notification_service
    app.extensions["time_scheduler"] = time_scheduler
    app.extensions["budget_repository"] = budget_repository
    app.extensions["expense_repository"] = expense_repository
    app.extensions["budget_service"] = budget_service
    app.extensions["expense_service"] = expense_service
    app.extensions["dashboard_service"] = dashboard_service
    app.extensions["summary_service"] = summary_service

    @app.before_request
    def load_authenticated_user():
        user_id = session.get("user_id")
        g.current_user = user_repository.find_by_id(user_id) if user_id else None
        if user_id and g.current_user is None:
            session.clear()
        # Catch up due local reminders whenever the application is accessed.
        # Notification infrastructure must not prevent core offline pages from loading.
        try:
            notification_service.process_due_notifications()
        except Exception:
            logging.getLogger(__name__).exception("Could not process local reminders")

    app.register_blueprint(AuthController(auth_service).blueprint)
    app.register_blueprint(DashboardController(dashboard_service).blueprint)
    app.register_blueprint(SchedulingController(appointment_service, task_service).blueprint)
    app.register_blueprint(GoalController(goal_service).blueprint)
    app.register_blueprint(EventController(event_service, notification_service).blueprint)
    app.register_blueprint(FinanceController(budget_service, expense_service).blueprint)
    app.register_blueprint(SummaryController(summary_service).blueprint)

    @app.route("/health")
    def health():
        return {"status": "ok", "application": "Personal Assistant"}

    @app.route("/favicon.ico")
    def favicon():
        return "", 204

    return app

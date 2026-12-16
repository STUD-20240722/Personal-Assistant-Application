"""Focused repository and infrastructure ports used for Dependency Inversion."""

from abc import ABC, abstractmethod
from datetime import datetime

from app.models.goal import Goal
from app.models.goal_progress import GoalProgress

from app.models.appointment import Appointment
from app.models.task import Task
from app.models.user import User


class UserRepositoryPort(ABC):
    @abstractmethod
    def find_by_email(self, email: str) -> User | None: ...

    @abstractmethod
    def find_by_id(self, user_id: str) -> User | None: ...

    @abstractmethod
    def add(self, user: User) -> User: ...

    @abstractmethod
    def update_profile(self, user_id: str, display_name: str, updated_at: str) -> User: ...

    @abstractmethod
    def update_password_hash(self, user_id: str, password_hash: str, updated_at: str) -> None: ...


class AppointmentRepositoryPort(ABC):
    @abstractmethod
    def add(self, appointment: Appointment) -> Appointment: ...

    @abstractmethod
    def find_by_id(self, owner_id: str, appointment_id: str) -> Appointment | None: ...

    @abstractmethod
    def list_for_owner(self, owner_id: str) -> list[Appointment]: ...

    @abstractmethod
    def update(self, appointment: Appointment) -> Appointment: ...

    @abstractmethod
    def delete(self, owner_id: str, appointment_id: str) -> None: ...


class TaskRepositoryPort(ABC):
    @abstractmethod
    def add(self, task: Task) -> Task: ...

    @abstractmethod
    def find_by_id(self, owner_id: str, task_id: str) -> Task | None: ...

    @abstractmethod
    def list_for_owner(self, owner_id: str) -> list[Task]: ...

    @abstractmethod
    def update(self, task: Task) -> Task: ...

    @abstractmethod
    def delete(self, owner_id: str, task_id: str) -> None: ...


class PasswordHasherPort(ABC):
    @abstractmethod
    def hash(self, raw_password: str) -> str: ...

    @abstractmethod
    def verify(self, raw_password: str, password_hash: str) -> bool: ...


class GoalRepositoryPort(ABC):
    """Persistence contract for goals and their progress history."""

    @abstractmethod
    def add(self, goal: Goal) -> Goal: ...

    @abstractmethod
    def find_by_id(self, owner_id: str, goal_id: str) -> Goal | None: ...

    @abstractmethod
    def list_for_owner(self, owner_id: str) -> list[Goal]: ...

    @abstractmethod
    def update(self, goal: Goal) -> Goal: ...

    @abstractmethod
    def delete(self, owner_id: str, goal_id: str) -> None: ...

    @abstractmethod
    def record_progress(self, goal: Goal, progress: GoalProgress) -> Goal: ...

    @abstractmethod
    def list_progress(self, owner_id: str, goal_id: str) -> list[GoalProgress]: ...


from app.models.event import Event
from app.models.notification import EventReminder


class EventRepositoryPort(ABC):
    """Event aggregate persistence, including its single reminder schedule."""

    @abstractmethod
    def add(self, event: Event) -> Event: ...

    @abstractmethod
    def find_by_id(self, owner_id: str, event_id: str) -> Event | None: ...

    @abstractmethod
    def list_for_owner(self, owner_id: str) -> list[Event]: ...

    @abstractmethod
    def update(self, event: Event) -> Event: ...

    @abstractmethod
    def delete(self, owner_id: str, event_id: str) -> None: ...


class NotificationRepositoryPort(ABC):
    """Persistence contract for due, fired and acknowledged local reminders."""

    @abstractmethod
    def claim_due(self, now: datetime) -> list[EventReminder]: ...

    @abstractmethod
    def list_unread_for_owner(self, owner_id: str) -> list[EventReminder]: ...

    @abstractmethod
    def mark_read(self, owner_id: str, notification_id: str, read_at: datetime) -> bool: ...

# Finance contracts live in a separate module to keep this file's existing
# account/scheduling contracts focused. Import them here for discoverability.
from app.repositories.finance_ports import BudgetRepositoryPort, ExpenseRepositoryPort  # noqa: E402,F401

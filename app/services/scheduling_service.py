"""Application use cases for appointments and tasks (UC-05, UC-06, UC-07)."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Generic, TypeVar
from uuid import uuid4

from app.domain_errors import NotFoundError, ValidationError
from app.models.appointment import Appointment
from app.models.conflict import SchedulingConflict
from app.models.enums import TaskPriority, TaskStatus
from app.models.task import Task
from app.repositories.ports import AppointmentRepositoryPort, TaskRepositoryPort
from app.services.conflict_service import ConflictService

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class SaveDecision(Generic[T]):
    """A save either succeeds or returns conflicts requiring an explicit override."""

    record: T | None
    conflicts: tuple[SchedulingConflict, ...] = ()

    @property
    def saved(self) -> bool:
        return self.record is not None


class AppointmentService:
    def __init__(self, repository: AppointmentRepositoryPort, conflicts: ConflictService):
        self._repository = repository
        self._conflicts = conflicts

    @staticmethod
    def _validated(title: str, start_time: datetime, end_time: datetime,
                   owner_id: str, location: str | None, notes: str | None,
                   record_id: str | None = None) -> Appointment:
        appointment = Appointment(
            id=record_id or str(uuid4()),
            owner_id=owner_id,
            title=(title or "").strip(),
            start_time=start_time,
            end_time=end_time,
            location=(location or "").strip() or None,
            notes=(notes or "").strip() or None,
        )
        try:
            appointment.validate()
        except (ValueError, TypeError) as exc:
            field = "title" if "Title" in str(exc) else "end_time"
            raise ValidationError(str(exc), field) from exc
        return appointment

    def create(self, owner_id: str, title: str, start_time: datetime, end_time: datetime,
               location: str | None = None, notes: str | None = None,
               confirm_conflict: bool = False) -> SaveDecision[Appointment]:
        candidate = self._validated(title, start_time, end_time, owner_id, location, notes)
        conflicts = tuple(self._conflicts.for_appointment(candidate))
        if conflicts and not confirm_conflict:
            return SaveDecision(record=None, conflicts=conflicts)
        return SaveDecision(record=self._repository.add(candidate))

    def update(self, owner_id: str, appointment_id: str, title: str,
               start_time: datetime, end_time: datetime, location: str | None = None,
               notes: str | None = None, confirm_conflict: bool = False) -> SaveDecision[Appointment]:
        if self._repository.find_by_id(owner_id, appointment_id) is None:
            raise NotFoundError("Appointment was not found.")
        candidate = self._validated(
            title, start_time, end_time, owner_id, location, notes, appointment_id
        )
        conflicts = tuple(self._conflicts.for_appointment(candidate))
        if conflicts and not confirm_conflict:
            return SaveDecision(record=None, conflicts=conflicts)
        return SaveDecision(record=self._repository.update(candidate))

    def get(self, owner_id: str, appointment_id: str) -> Appointment:
        appointment = self._repository.find_by_id(owner_id, appointment_id)
        if appointment is None:
            raise NotFoundError("Appointment was not found.")
        return appointment

    def list(self, owner_id: str, start_date: str | None = None,
             end_date: str | None = None) -> list[Appointment]:
        start = self._parse_filter_date(start_date, "start_date")
        end = self._parse_filter_date(end_date, "end_date")
        if start and end and end < start:
            raise ValidationError("End date must be on or after start date.", "end_date")
        records = self._repository.list_for_owner(owner_id)
        if start:
            records = [item for item in records if item.start_time.date() >= start]
        if end:
            records = [item for item in records if item.start_time.date() <= end]
        return sorted(records, key=lambda item: item.start_time)

    def delete(self, owner_id: str, appointment_id: str, confirmed: bool) -> None:
        if not confirmed:
            raise ValidationError("Please confirm appointment deletion.", "confirm_delete")
        self._repository.delete(owner_id, appointment_id)

    @staticmethod
    def _parse_filter_date(value: str | None, field: str) -> date | None:
        if not value:
            return None
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise ValidationError("Enter a valid date.", field) from exc


class TaskService:
    def __init__(self, repository: TaskRepositoryPort, conflicts: ConflictService):
        self._repository = repository
        self._conflicts = conflicts

    @staticmethod
    def _validated(owner_id: str, title: str, due_date: datetime,
                   priority: str | TaskPriority, status: str | TaskStatus,
                   record_id: str | None = None) -> Task:
        try:
            parsed_priority = priority if isinstance(priority, TaskPriority) else TaskPriority(priority)
        except (ValueError, TypeError) as exc:
            raise ValidationError("Priority must be Low, Medium, or High.", "priority") from exc
        try:
            parsed_status = status if isinstance(status, TaskStatus) else TaskStatus(status)
        except (ValueError, TypeError) as exc:
            raise ValidationError(
                "Status must be Not Started, In Progress, or Completed.", "status"
            ) from exc
        task = Task(
            id=record_id or str(uuid4()),
            owner_id=owner_id,
            title=(title or "").strip(),
            due_date=due_date,
            priority=parsed_priority,
            status=parsed_status,
        )
        try:
            task.validate()
        except (ValueError, TypeError) as exc:
            field = "title" if "Title" in str(exc) else "due_date"
            raise ValidationError(str(exc), field) from exc
        return task

    def create(self, owner_id: str, title: str, due_date: datetime,
               priority: str | TaskPriority = TaskPriority.MEDIUM,
               status: str | TaskStatus = TaskStatus.NOT_STARTED,
               confirm_conflict: bool = False) -> SaveDecision[Task]:
        candidate = self._validated(owner_id, title, due_date, priority, status)
        conflicts = tuple(self._conflicts.for_task(candidate))
        if conflicts and not confirm_conflict:
            return SaveDecision(record=None, conflicts=conflicts)
        return SaveDecision(record=self._repository.add(candidate))

    def update(self, owner_id: str, task_id: str, title: str, due_date: datetime,
               priority: str | TaskPriority, status: str | TaskStatus,
               confirm_conflict: bool = False) -> SaveDecision[Task]:
        if self._repository.find_by_id(owner_id, task_id) is None:
            raise NotFoundError("Task was not found.")
        candidate = self._validated(owner_id, title, due_date, priority, status, task_id)
        conflicts = tuple(self._conflicts.for_task(candidate))
        if conflicts and not confirm_conflict:
            return SaveDecision(record=None, conflicts=conflicts)
        return SaveDecision(record=self._repository.update(candidate))

    def get(self, owner_id: str, task_id: str) -> Task:
        task = self._repository.find_by_id(owner_id, task_id)
        if task is None:
            raise NotFoundError("Task was not found.")
        return task

    def list(self, owner_id: str, status: str | None = None,
             priority: str | None = None, due_from: str | None = None,
             due_to: str | None = None) -> list[Task]:
        parsed_status = self._parse_enum(status, TaskStatus, "status")
        parsed_priority = self._parse_enum(priority, TaskPriority, "priority")
        start = AppointmentService._parse_filter_date(due_from, "due_from")
        end = AppointmentService._parse_filter_date(due_to, "due_to")
        if start and end and end < start:
            raise ValidationError("Due date end must be on or after start date.", "due_to")
        records = self._repository.list_for_owner(owner_id)
        if parsed_status:
            records = [item for item in records if item.status == parsed_status]
        if parsed_priority:
            records = [item for item in records if item.priority == parsed_priority]
        if start:
            records = [item for item in records if item.due_date.date() >= start]
        if end:
            records = [item for item in records if item.due_date.date() <= end]
        return sorted(records, key=lambda item: item.due_date)

    def update_status(self, owner_id: str, task_id: str, status: str | TaskStatus) -> Task:
        task = self.get(owner_id, task_id)
        parsed_status = self._parse_enum(status, TaskStatus, "status")
        if parsed_status is None:
            raise ValidationError("Choose a task status.", "status")
        task.update_status(parsed_status)
        return self._repository.update(task)

    def delete(self, owner_id: str, task_id: str, confirmed: bool) -> None:
        if not confirmed:
            raise ValidationError("Please confirm task deletion.", "confirm_delete")
        self._repository.delete(owner_id, task_id)

    @staticmethod
    def _parse_enum(value, enum_type, field):
        if value in (None, ""):
            return None
        try:
            return value if isinstance(value, enum_type) else enum_type(value)
        except (ValueError, TypeError) as exc:
            allowed = ", ".join(item.value for item in enum_type)
            raise ValidationError(f"Choose one of: {allowed}.", field) from exc

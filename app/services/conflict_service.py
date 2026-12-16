"""Conflict detection for appointment overlap and task deadlines inside appointments."""

from app.models.appointment import Appointment
from app.models.conflict import SchedulingConflict
from app.models.task import Task
from app.repositories.ports import AppointmentRepositoryPort, TaskRepositoryPort


class ConflictService:
    """Coordinates read-only checks; it never persists or blocks an override."""

    def __init__(self, appointments: AppointmentRepositoryPort, tasks: TaskRepositoryPort):
        self._appointments = appointments
        self._tasks = tasks

    def for_appointment(self, candidate: Appointment) -> list[SchedulingConflict]:
        conflicts: list[SchedulingConflict] = []
        for existing in self._appointments.list_for_owner(candidate.owner_id):
            if existing.id == candidate.id:
                continue
            # Half-open intervals: 10:00–11:00 and 11:00–12:00 do not overlap.
            if existing.start_time < candidate.end_time and existing.end_time > candidate.start_time:
                conflicts.append(
                    SchedulingConflict(
                        kind="Overlapping appointment",
                        record_id=existing.id,
                        title=existing.title,
                        start=existing.start_time,
                        end=existing.end_time,
                    )
                )
        for task in self._tasks.list_for_owner(candidate.owner_id):
            if candidate.start_time <= task.due_date < candidate.end_time:
                conflicts.append(
                    SchedulingConflict(
                        kind="Task deadline inside appointment",
                        record_id=task.id,
                        title=task.title,
                        start=task.due_date,
                    )
                )
        return sorted(conflicts, key=lambda conflict: conflict.start)

    def for_task(self, candidate: Task) -> list[SchedulingConflict]:
        conflicts = []
        for appointment in self._appointments.list_for_owner(candidate.owner_id):
            if appointment.start_time <= candidate.due_date < appointment.end_time:
                conflicts.append(
                    SchedulingConflict(
                        kind="Task deadline inside appointment",
                        record_id=appointment.id,
                        title=appointment.title,
                        start=appointment.start_time,
                        end=appointment.end_time,
                    )
                )
        return sorted(conflicts, key=lambda conflict: conflict.start)

"""Read-only aggregation for UC-17's fixed four-section dashboard."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.models.goal import Goal
from app.models.task import Task
from app.models.enums import GoalStatus, TaskStatus
from app.services.budget_service import BudgetService, BudgetStatus
from app.services.event_service import EventService
from app.services.goal_service import GoalService
from app.services.scheduling_service import AppointmentService, TaskService


@dataclass(frozen=True, slots=True)
class DashboardCommitment:
    """A read-only appointment or event card displayed in the same timeline."""

    kind: str
    record_id: str
    title: str
    starts_at: datetime
    location: str | None = None


@dataclass(frozen=True, slots=True)
class DashboardGoal:
    goal: Goal
    percentage: float


@dataclass(frozen=True, slots=True)
class DashboardSnapshot:
    appointments_events: tuple[DashboardCommitment, ...]
    pending_tasks: tuple[Task, ...]
    active_goals: tuple[DashboardGoal, ...]
    budget_statuses: tuple[BudgetStatus, ...]


class DashboardService:
    """Aggregates existing module services without owning their business rules."""

    def __init__(
        self,
        appointments: AppointmentService,
        tasks: TaskService,
        goals: GoalService,
        events: EventService,
        budgets: BudgetService,
    ) -> None:
        self._appointments = appointments
        self._tasks = tasks
        self._goals = goals
        self._events = events
        self._budgets = budgets

    def snapshot(
        self, owner_id: str, now: datetime | None = None, limit: int = 5
    ) -> DashboardSnapshot:
        current = now or datetime.now().astimezone()

        commitments: list[DashboardCommitment] = []
        for item in self._appointments.list(owner_id):
            if item.start_time >= current:
                commitments.append(DashboardCommitment(
                    kind="Appointment", record_id=item.id, title=item.title,
                    starts_at=item.start_time, location=item.location,
                ))
        for item in self._events.list(owner_id):
            if item.event_datetime >= current:
                commitments.append(DashboardCommitment(
                    kind="Event", record_id=item.id, title=item.title,
                    starts_at=item.event_datetime, location=item.location,
                ))
        commitments.sort(key=lambda item: item.starts_at)

        pending_tasks = tuple(
            item for item in self._tasks.list(owner_id)
            if item.status is not TaskStatus.COMPLETED
        )[:limit]

        # PendingCompletion remains visible because the user still needs to
        # confirm or decline completion; only explicitly completed goals leave.
        active_goals = tuple(
            DashboardGoal(goal=item, percentage=round(item.calculate_percentage(current.date()), 1))
            for item in self._goals.list(owner_id)
            if item.status is not GoalStatus.COMPLETED
        )[:limit]

        current_budgets = tuple(
            item for item in self._budgets.statuses(owner_id, current.date())
            if item.is_current_period
        )[:limit]

        return DashboardSnapshot(
            appointments_events=tuple(commitments[:limit]),
            pending_tasks=pending_tasks,
            active_goals=active_goals,
            budget_statuses=current_budgets,
        )

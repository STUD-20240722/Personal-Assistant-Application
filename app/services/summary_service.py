"""Filtered goal-progress and financial summaries for UC-18 / FR-23."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.domain_errors import ValidationError
from app.models.enums import GoalStatus, TaskPriority, TaskStatus
from app.models.goal import Goal
from app.models.goal_progress import GoalProgress
from app.models.expense import Expense
from app.models.task import Task
from app.services.expense_service import ExpenseService
from app.services.goal_service import GoalService
from app.services.scheduling_service import TaskService


@dataclass(frozen=True, slots=True)
class GoalSummaryRow:
    goal: Goal
    percentage: float
    progress_updates: tuple[GoalProgress, ...]
    period_progress: Decimal


@dataclass(frozen=True, slots=True)
class SummarySnapshot:
    expenses: tuple[Expense, ...]
    total_expenses: Decimal
    expenses_by_category: tuple[tuple[str, Decimal], ...]
    goal_rows: tuple[GoalSummaryRow, ...]
    tasks: tuple[Task, ...]
    categories: tuple[str, ...]
    goals_for_filter: tuple[Goal, ...]
    has_results: bool


class SummaryService:
    """Combines filtered module data; does not write or mutate application records."""

    def __init__(
        self, expenses: ExpenseService, goals: GoalService, tasks: TaskService
    ) -> None:
        self._expenses = expenses
        self._goals = goals
        self._tasks = tasks

    def summarize(
        self,
        owner_id: str,
        start_date: str | None = None,
        end_date: str | None = None,
        category: str | None = None,
        status: str | None = None,
        priority: str | None = None,
        goal_id: str | None = None,
        task_status: str | None = None,
    ) -> SummarySnapshot:
        start = self._parse_date(start_date, "start_date")
        end = self._parse_date(end_date, "end_date")
        if start and end and end < start:
            raise ValidationError("End date must be on or after start date.", "end_date")

        selected_goal_status = self._parse_enum(status, GoalStatus, "status")
        selected_priority = self._parse_enum(priority, TaskPriority, "priority")
        selected_task_status = self._parse_enum(task_status, TaskStatus, "task_status")

        all_expenses = self._expenses.list(owner_id)
        categories = tuple(sorted({item.category for item in all_expenses}, key=str.casefold))
        expense_records = self._expenses.list(owner_id, start, end, category or None)
        total = sum((item.amount for item in expense_records), Decimal("0"))
        category_totals: dict[str, Decimal] = {}
        for item in expense_records:
            category_totals[item.category] = category_totals.get(item.category, Decimal("0")) + item.amount
        expenses_by_category = tuple(sorted(category_totals.items(), key=lambda pair: pair[0].casefold()))

        goals = self._goals.list(owner_id)
        goals_for_filter = tuple(goals)
        selected_goals = [item for item in goals if (not goal_id or item.id == goal_id)]
        if selected_goal_status is not None:
            selected_goals = [item for item in selected_goals if item.status is selected_goal_status]

        goal_rows: list[GoalSummaryRow] = []
        matching_progress: list[GoalProgress] = []
        for goal in selected_goals:
            history = self._goals.progress_history(owner_id, goal.id)
            if start:
                history = [entry for entry in history if entry.recorded_at.astimezone().date() >= start]
            if end:
                history = [entry for entry in history if entry.recorded_at.astimezone().date() <= end]
            matching_progress.extend(history)
            period_progress = sum((entry.amount for entry in history), Decimal("0"))
            goal_rows.append(GoalSummaryRow(
                goal=goal,
                percentage=round(goal.calculate_percentage(), 1),
                progress_updates=tuple(history),
                period_progress=period_progress,
            ))

        # UC-18 explicitly lists priority as a summary filter, although FR-23's
        # two named summary domains are goals and finances. This task-context
        # panel makes the priority filter meaningful without changing those totals.
        task_records = self._tasks.list(
            owner_id,
            status=selected_task_status.value if selected_task_status else None,
            priority=selected_priority.value if selected_priority else None,
            due_from=start.isoformat() if start else None,
            due_to=end.isoformat() if end else None,
        )

        has_results = bool(expense_records or goal_rows or matching_progress or task_records)
        return SummarySnapshot(
            expenses=tuple(expense_records),
            total_expenses=total,
            expenses_by_category=expenses_by_category,
            goal_rows=tuple(goal_rows),
            tasks=tuple(task_records),
            categories=categories,
            goals_for_filter=goals_for_filter,
            has_results=has_results,
        )

    @staticmethod
    def _parse_date(value: str | None, field: str) -> date | None:
        if value is None or not str(value).strip():
            return None
        try:
            return date.fromisoformat(str(value).strip())
        except ValueError as exc:
            raise ValidationError("Enter a valid date.", field) from exc

    @staticmethod
    def _parse_enum(value, enum_type, field):
        if value in (None, ""):
            return None
        try:
            return value if isinstance(value, enum_type) else enum_type(value)
        except (ValueError, TypeError) as exc:
            allowed = ", ".join(item.value for item in enum_type)
            raise ValidationError(f"Choose one of: {allowed}.", field) from exc

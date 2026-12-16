from __future__ import annotations

"""Goal management and progress use cases (UC-08 and UC-09)."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from app.domain_errors import NotFoundError, ValidationError
from app.models.enums import GoalStatus
from app.models.goal import Goal
from app.models.goal_progress import GoalProgress
from app.repositories.ports import GoalRepositoryPort


@dataclass(frozen=True, slots=True)
class GoalProgressDecision:
    goal: Goal
    percentage: float
    completion_confirmation_required: bool


class GoalService:
    def __init__(self, repository: GoalRepositoryPort):
        self._repository = repository

    def create(
        self, owner_id: str, title: str, target_value: str | Decimal | None,
        target_date: str | date | None, description: str | None = None,
        start_date: str | date | None = None,
    ) -> Goal:
        parsed_target = self._parse_target_value(target_value)
        parsed_date = self._parse_date(target_date, "target_date")
        parsed_start = self._parse_date(start_date, "start_date") or date.today()
        candidate = self._build_goal(
            owner_id=owner_id, title=title, target_value=parsed_target,
            target_date=parsed_date, current_progress=Decimal("0"),
            description=description, status=GoalStatus.ACTIVE,
            start_date=parsed_start, completion_prompt_dismissed=False,
        )
        return self._repository.add(candidate)

    def update(
        self, owner_id: str, goal_id: str, title: str,
        target_value: str | Decimal | None, target_date: str | date | None,
        description: str | None = None,
    ) -> Goal:
        existing = self.get(owner_id, goal_id)
        parsed_target = self._parse_target_value(target_value)
        parsed_date = self._parse_date(target_date, "target_date")
        if parsed_target is None and parsed_date is None:
            raise ValidationError("Enter a target value, a target date, or both.", "target_value")
        if parsed_target is not None and existing.current_progress > parsed_target:
            raise ValidationError(
                "Target value cannot be lower than the progress already recorded.",
                "target_value",
            )
        target_changed = (
            parsed_target != existing.target_value or parsed_date != existing.target_date
        )
        next_status = existing.status
        if target_changed and existing.status is GoalStatus.PENDING_COMPLETION:
            next_status = GoalStatus.ACTIVE
        candidate = self._build_goal(
            owner_id=owner_id, title=title, target_value=parsed_target,
            target_date=parsed_date, current_progress=existing.current_progress,
            description=description, status=next_status,
            start_date=existing.start_date, record_id=existing.id,
            completion_prompt_dismissed=(
                False if target_changed else existing.completion_prompt_dismissed
            ),
        )
        return self._repository.update(candidate)

    def get(self, owner_id: str, goal_id: str) -> Goal:
        goal = self._repository.find_by_id(owner_id, goal_id)
        if goal is None:
            raise NotFoundError("Goal was not found.")
        return goal

    def list(self, owner_id: str) -> list[Goal]:
        goals = self._repository.list_for_owner(owner_id)
        resolved: list[Goal] = []
        for goal in goals:
            # Date-only goals reach 100% as time elapses (BR-14). Move them into
            # PendingCompletion once, unless the user already declined the prompt.
            if (
                goal.status is GoalStatus.ACTIVE
                and goal.target_value is None
                and goal.target_date is not None
                and not goal.completion_prompt_dismissed
                and goal.calculate_percentage() >= 100.0
            ):
                goal = self._build_goal(
                    owner_id=goal.owner_id, title=goal.title,
                    target_value=goal.target_value, target_date=goal.target_date,
                    current_progress=goal.current_progress, description=goal.description,
                    status=GoalStatus.PENDING_COMPLETION, start_date=goal.start_date,
                    record_id=goal.id, completion_prompt_dismissed=False,
                )
                self._repository.update(goal)
            resolved.append(goal)
        return resolved

    def delete(self, owner_id: str, goal_id: str, confirmed: bool) -> None:
        if not confirmed:
            raise ValidationError("Please confirm goal deletion.", "confirm_delete")
        self.get(owner_id, goal_id)
        self._repository.delete(owner_id, goal_id)

    def progress_history(self, owner_id: str, goal_id: str) -> list[GoalProgress]:
        return self._repository.list_progress(owner_id, goal_id)

    def add_progress(
        self, owner_id: str, goal_id: str, amount: str | Decimal,
    ) -> GoalProgressDecision:
        goal = self.get(owner_id, goal_id)
        if goal.status is not GoalStatus.ACTIVE:
            raise ValidationError("Only active goals can receive progress updates.", "amount")
        if goal.target_value is None:
            raise ValidationError(
                "Progress updates require a numeric target value. Date-only goal progress is calculated from time.",
                "amount",
            )
        parsed_amount = self._parse_progress_amount(amount)
        new_progress = goal.current_progress + parsed_amount
        if new_progress > goal.target_value:
            raise ValidationError("Progress update cannot exceed the target value.", "amount")

        new_status = (
            GoalStatus.PENDING_COMPLETION
            if new_progress >= goal.target_value
            else GoalStatus.ACTIVE
        )
        updated = self._build_goal(
            owner_id=goal.owner_id, title=goal.title,
            target_value=goal.target_value, target_date=goal.target_date,
            current_progress=new_progress, description=goal.description,
            status=new_status, start_date=goal.start_date, record_id=goal.id,
            completion_prompt_dismissed=False,
        )
        progress = GoalProgress(
            id=str(uuid4()), goal_id=goal.id, owner_id=owner_id,
            amount=parsed_amount, recorded_at=datetime.now().astimezone(),
        )
        self._repository.record_progress(updated, progress)
        return GoalProgressDecision(
            goal=updated,
            percentage=updated.calculate_percentage(),
            completion_confirmation_required=new_status is GoalStatus.PENDING_COMPLETION,
        )

    def resolve_completion(self, owner_id: str, goal_id: str, confirmed: bool) -> Goal:
        goal = self.get(owner_id, goal_id)
        if goal.status is not GoalStatus.PENDING_COMPLETION:
            raise ValidationError("This goal is not awaiting completion confirmation.", "completion")
        resolved_status = GoalStatus.COMPLETED if confirmed else GoalStatus.ACTIVE
        updated = self._build_goal(
            owner_id=goal.owner_id, title=goal.title,
            target_value=goal.target_value, target_date=goal.target_date,
            current_progress=goal.current_progress, description=goal.description,
            status=resolved_status, start_date=goal.start_date, record_id=goal.id,
            completion_prompt_dismissed=not confirmed,
        )
        return self._repository.update(updated)

    @staticmethod
    def _parse_target_value(value: str | Decimal | None) -> Decimal | None:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        try:
            result = Decimal(str(value).strip())
        except (InvalidOperation, ValueError) as exc:
            raise ValidationError("Enter a valid numeric target value.", "target_value") from exc
        if not result.is_finite() or result <= 0:
            raise ValidationError("Target value must be greater than zero.", "target_value")
        return result

    @staticmethod
    def _parse_progress_amount(value: str | Decimal) -> Decimal:
        try:
            result = Decimal(str(value).strip())
        except (InvalidOperation, ValueError, AttributeError) as exc:
            raise ValidationError("Enter a valid numeric progress update.", "amount") from exc
        if not result.is_finite() or result < 0:
            raise ValidationError("Progress update cannot be negative and must be numeric.", "amount")
        return result

    @staticmethod
    def _parse_date(value: str | date | None, field: str) -> date | None:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        if isinstance(value, date) and not isinstance(value, datetime):
            return value
        try:
            return date.fromisoformat(str(value).strip())
        except (TypeError, ValueError) as exc:
            raise ValidationError("Enter a valid date.", field) from exc

    @staticmethod
    def _build_goal(
        owner_id: str, title: str, target_value: Decimal | None,
        target_date: date | None, current_progress: Decimal,
        description: str | None, status: GoalStatus,
        start_date: date, record_id: str | None = None,
        completion_prompt_dismissed: bool = False,
    ) -> Goal:
        clean_title = (title or "").strip()
        clean_description = (description or "").strip() or None
        try:
            return Goal(
                id=record_id or str(uuid4()), owner_id=owner_id,
                title=clean_title, target_value=target_value,
                target_date=target_date, current_progress=current_progress,
                description=clean_description, status=status, start_date=start_date,
                completion_prompt_dismissed=completion_prompt_dismissed,
            )
        except (TypeError, ValueError) as exc:
            field = "title" if "Title" in str(exc) else "target_value"
            raise ValidationError(str(exc), field) from exc

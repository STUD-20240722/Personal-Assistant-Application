from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from app.models.enums import GoalStatus


@dataclass(slots=True)
class Goal:
    id: str
    owner_id: str
    title: str
    target_value: Decimal | None = None
    target_date: date | None = None
    current_progress: Decimal = Decimal("0")
    description: str | None = None
    status: GoalStatus = GoalStatus.ACTIVE
    # BR-14 needs a start date when a goal is date-targeted only.
    start_date: date = field(default_factory=date.today)
    # Internal acknowledgement prevents repeating a declined date-only completion prompt.
    completion_prompt_dismissed: bool = False

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise ValueError("Title is required.")
        if self.target_value is None and self.target_date is None:
            raise ValueError("A goal must have a target value, a target date, or both.")
        if self.target_value is not None and self.target_value <= 0:
            raise ValueError("Target value must be greater than zero.")
        if self.current_progress < 0:
            raise ValueError("Progress cannot be negative.")
        if self.target_value is not None and self.current_progress > self.target_value:
            raise ValueError("Progress cannot exceed the target value.")

    def calculate_percentage(self, today: date | None = None) -> float:
        if self.target_value is not None:
            return min(100.0, float((self.current_progress / self.target_value) * 100))
        assert self.target_date is not None
        current_date = today or date.today()
        duration_days = (self.target_date - self.start_date).days
        elapsed_days = (current_date - self.start_date).days
        if duration_days <= 0:
            return 100.0 if current_date >= self.target_date else 0.0
        return max(0.0, min(100.0, (elapsed_days / duration_days) * 100))

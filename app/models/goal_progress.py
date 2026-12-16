"""Immutable history entry for a goal progress update."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class GoalProgress:
    id: str
    goal_id: str
    owner_id: str
    amount: Decimal
    recorded_at: datetime

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError("Progress update cannot be negative.")
        if self.recorded_at.tzinfo is None or self.recorded_at.utcoffset() is None:
            raise ValueError("Progress timestamp must use the device time zone.")

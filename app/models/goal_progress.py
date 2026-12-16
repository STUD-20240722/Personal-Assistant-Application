from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(slots=True)
class GoalProgress:
    id: str
    goal_id: str
    owner_id: str
    amount: Decimal
    recorded_at: datetime

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(slots=True)
class Budget:
    id: str
    owner_id: str
    period_start: date
    period_end: date
    amount: Decimal
    category: str | None = None
    alert_threshold: int = 80
    alert_generated: bool = False

    def validate(self) -> None:
        if self.period_end < self.period_start:
            raise ValueError("Budget end date must not be before start date.")
        if not self.amount.is_finite() or self.amount <= 0:
            raise ValueError("Budget must be > 0")
        if not 1 <= self.alert_threshold <= 100:
            raise ValueError("Alert threshold must be between 1 and 100.")

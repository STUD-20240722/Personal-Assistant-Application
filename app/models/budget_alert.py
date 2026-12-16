from dataclasses import dataclass
from datetime import date, datetime

from app.models.enums import BudgetAlertType


@dataclass(frozen=True, slots=True)
class BudgetAlert:
    id: str
    budget_id: str
    owner_id: str
    period_start: date
    period_end: date
    alert_type: BudgetAlertType
    created_at: datetime
    category: str | None = None

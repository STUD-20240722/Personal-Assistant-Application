from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(slots=True)
class Expense:
    id: str
    owner_id: str
    amount: Decimal
    expense_date: date
    category: str
    description: str | None = None

    def validate(self) -> None:
        if not self.amount.is_finite() or self.amount <= 0:
            raise ValueError("Expense amount must be greater than zero.")
        if not self.category.strip():
            raise ValueError("Category is required.")

"""Finance repository contracts used by the finance application services."""

from abc import ABC, abstractmethod
from datetime import date, datetime
from decimal import Decimal

from app.models.budget import Budget
from app.models.budget_alert import BudgetAlert
from app.models.enums import BudgetAlertType
from app.models.expense import Expense


class BudgetRepositoryPort(ABC):
    @abstractmethod
    def list_owner_ids(self) -> list[str]: ...

    @abstractmethod
    def add(self, budget: Budget) -> Budget: ...

    @abstractmethod
    def find_by_id(self, owner_id: str, budget_id: str) -> Budget | None: ...

    @abstractmethod
    def list_for_owner(self, owner_id: str) -> list[Budget]: ...

    @abstractmethod
    def update(self, budget: Budget) -> Budget: ...

    @abstractmethod
    def delete(self, owner_id: str, budget_id: str) -> None: ...

    @abstractmethod
    def has_alert(self, owner_id: str, budget_id: str, alert_type: BudgetAlertType) -> bool: ...

    @abstractmethod
    def add_alert_if_missing(
        self, budget: Budget, alert_type: BudgetAlertType, created_at: datetime
    ) -> BudgetAlert | None: ...

    @abstractmethod
    def list_alerts_for_owner(self, owner_id: str) -> list[BudgetAlert]: ...


class ExpenseRepositoryPort(ABC):
    @abstractmethod
    def add(self, expense: Expense) -> Expense: ...

    @abstractmethod
    def find_by_id(self, owner_id: str, expense_id: str) -> Expense | None: ...

    @abstractmethod
    def list_for_owner(
        self, owner_id: str, start_date: date | None = None,
        end_date: date | None = None, category: str | None = None,
    ) -> list[Expense]: ...

    @abstractmethod
    def update(self, expense: Expense) -> Expense: ...

    @abstractmethod
    def delete(self, owner_id: str, expense_id: str) -> None: ...

    @abstractmethod
    def total_for_budget(self, owner_id: str, budget: Budget) -> Decimal: ...

    @abstractmethod
    def total_for_period(
        self, owner_id: str, start_date: date, end_date: date,
        category: str | None = None,
    ) -> Decimal: ...

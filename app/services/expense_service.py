"""Expense CRUD, structured filtering and post-mutation budget recalculation (UC-13/UC-14)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from app.domain_errors import NotFoundError, ValidationError
from app.models.budget_alert import BudgetAlert
from app.models.expense import Expense
from app.repositories.finance_ports import ExpenseRepositoryPort
from app.services.budget_service import BudgetService


@dataclass(frozen=True, slots=True)
class ExpenseMutationResult:
    expense: Expense
    alerts: tuple[BudgetAlert, ...]


class ExpenseService:
    def __init__(self, repository: ExpenseRepositoryPort, budgets: BudgetService):
        self._repository = repository
        self._budgets = budgets

    def create(
        self, owner_id: str, amount: str | Decimal, expense_date: str | date,
        category: str, description: str | None = None,
        now: datetime | None = None,
    ) -> ExpenseMutationResult:
        expense = self._build(owner_id, amount, expense_date, category, description)
        saved = self._repository.add(expense)
        alerts = self._budgets.evaluate_for_owner(owner_id, now)
        return ExpenseMutationResult(saved, tuple(alerts))

    def update(
        self, owner_id: str, expense_id: str, amount: str | Decimal,
        expense_date: str | date, category: str, description: str | None = None,
        now: datetime | None = None,
    ) -> ExpenseMutationResult:
        self.get(owner_id, expense_id)
        expense = self._build(
            owner_id, amount, expense_date, category, description, expense_id=expense_id
        )
        saved = self._repository.update(expense)
        alerts = self._budgets.evaluate_for_owner(owner_id, now)
        return ExpenseMutationResult(saved, tuple(alerts))

    def get(self, owner_id: str, expense_id: str) -> Expense:
        expense = self._repository.find_by_id(owner_id, expense_id)
        if expense is None:
            raise NotFoundError("Expense was not found.")
        return expense

    def list(
        self, owner_id: str, start_date: str | date | None = None,
        end_date: str | date | None = None, category: str | None = None,
    ) -> list[Expense]:
        start = self._parse_date(start_date, "start_date") if start_date else None
        end = self._parse_date(end_date, "end_date") if end_date else None
        if start and end and end < start:
            raise ValidationError("End date must not be before start date.", "end_date")
        return self._repository.list_for_owner(owner_id, start, end, category)

    def total(
        self, owner_id: str, start_date: str | date, end_date: str | date,
        category: str | None = None,
    ) -> Decimal:
        start = self._parse_date(start_date, "start_date")
        end = self._parse_date(end_date, "end_date")
        if end < start:
            raise ValidationError("End date must not be before start date.", "end_date")
        return self._repository.total_for_period(owner_id, start, end, category)

    def delete(self, owner_id: str, expense_id: str, confirmed: bool, now: datetime | None = None) -> None:
        if not confirmed:
            raise ValidationError("Please confirm expense deletion.", "confirm_delete")
        self.get(owner_id, expense_id)
        self._repository.delete(owner_id, expense_id)
        self._budgets.evaluate_for_owner(owner_id, now)

    @staticmethod
    def _build(
        owner_id: str, amount: str | Decimal, expense_date: str | date,
        category: str, description: str | None, expense_id: str | None = None,
    ) -> Expense:
        try:
            parsed_amount = Decimal(str(amount).strip())
        except (InvalidOperation, ValueError, AttributeError) as exc:
            raise ValidationError("Expense amount must be numeric and greater than zero.", "amount") from exc
        if not parsed_amount.is_finite() or parsed_amount <= 0:
            raise ValidationError("Expense amount must be greater than zero.", "amount")
        parsed_date = ExpenseService._parse_date(expense_date, "expense_date")
        clean_category = (category or "").strip()
        if not clean_category:
            raise ValidationError("Category is required.", "category")
        if len(clean_category) > 100:
            raise ValidationError("Category must be 100 characters or fewer.", "category")
        clean_description = (description or "").strip() or None
        if clean_description and len(clean_description) > 2000:
            raise ValidationError("Description must be 2000 characters or fewer.", "description")
        expense = Expense(
            id=expense_id or str(uuid4()), owner_id=owner_id,
            amount=parsed_amount, expense_date=parsed_date,
            category=clean_category, description=clean_description,
        )
        try:
            expense.validate()
        except ValueError as exc:
            field = "category" if "category" in str(exc).lower() else "amount"
            raise ValidationError(str(exc), field) from exc
        return expense

    @staticmethod
    def _parse_date(value: str | date, field: str) -> date:
        if isinstance(value, datetime):
            raise ValidationError("Enter a valid date.", field)
        if isinstance(value, date):
            return value
        try:
            return date.fromisoformat(str(value or "").strip())
        except (TypeError, ValueError) as exc:
            raise ValidationError("Enter a valid date.", field) from exc

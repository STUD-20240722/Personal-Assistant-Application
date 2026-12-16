"""Budget management, status calculations and budget alert evaluation (UC-12, UC-15, UC-16)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from app.domain_errors import NotFoundError, ValidationError
from app.models.budget import Budget
from app.models.budget_alert import BudgetAlert
from app.models.enums import BudgetAlertType, BudgetState
from app.repositories.finance_ports import BudgetRepositoryPort, ExpenseRepositoryPort


@dataclass(frozen=True, slots=True)
class BudgetStatus:
    budget: Budget
    total_expenses: Decimal
    remaining: Decimal
    usage_percentage: Decimal
    state: BudgetState
    is_current_period: bool


class BudgetService:
    DEFAULT_ALERT_THRESHOLD = 80

    def __init__(
        self, budgets: BudgetRepositoryPort, expenses: ExpenseRepositoryPort
    ):
        self._budgets = budgets
        self._expenses = expenses

    def create(
        self, owner_id: str, period_start: str | date, period_end: str | date,
        amount: str | Decimal, category: str | None = None,
        alert_threshold: str | int | None = None,
    ) -> Budget:
        budget = self._build(
            owner_id=owner_id, period_start=period_start, period_end=period_end,
            amount=amount, category=category,
            alert_threshold=self.DEFAULT_ALERT_THRESHOLD if alert_threshold in (None, "") else alert_threshold,
        )
        saved = self._budgets.add(budget)
        # Existing expenses may already have crossed the new budget threshold.
        self.evaluate_for_owner(owner_id)
        return saved

    def update(
        self, owner_id: str, budget_id: str, period_start: str | date,
        period_end: str | date, amount: str | Decimal,
        category: str | None = None, alert_threshold: str | int | None = None,
    ) -> Budget:
        self.get(owner_id, budget_id)
        budget = self._build(
            owner_id=owner_id, period_start=period_start, period_end=period_end,
            amount=amount, category=category,
            alert_threshold=self.DEFAULT_ALERT_THRESHOLD if alert_threshold in (None, "") else alert_threshold,
            budget_id=budget_id,
        )
        saved = self._budgets.update(budget)
        # Editing is the explicit business-rule reset point for alert deduplication.
        self.evaluate_for_owner(owner_id)
        return saved

    def get(self, owner_id: str, budget_id: str) -> Budget:
        budget = self._budgets.find_by_id(owner_id, budget_id)
        if budget is None:
            raise NotFoundError("Budget was not found.")
        return budget

    def list(self, owner_id: str) -> list[Budget]:
        return self._budgets.list_for_owner(owner_id)

    def delete(self, owner_id: str, budget_id: str, confirmed: bool) -> None:
        if not confirmed:
            raise ValidationError("Please confirm budget deletion.", "confirm_delete")
        self.get(owner_id, budget_id)
        self._budgets.delete(owner_id, budget_id)
        # Expenses remain stored as unbudgeted records (BR-09 / Section 2.1.7).

    def statuses(self, owner_id: str, as_of: date | None = None) -> list[BudgetStatus]:
        today = as_of or date.today()
        result: list[BudgetStatus] = []
        for budget in self._budgets.list_for_owner(owner_id):
            spent = self._expenses.total_for_budget(owner_id, budget)
            threshold_amount = budget.amount * Decimal(budget.alert_threshold) / Decimal(100)
            state = (
                BudgetState.OVER_BUDGET if spent >= budget.amount
                else BudgetState.THRESHOLD_REACHED if spent >= threshold_amount
                else BudgetState.ACTIVE
            )
            result.append(BudgetStatus(
                budget=budget,
                total_expenses=spent,
                remaining=budget.amount - spent,
                usage_percentage=(spent / budget.amount * Decimal(100)),
                state=state,
                is_current_period=budget.period_start <= today <= budget.period_end,
            ))
        return result

    def status(self, owner_id: str, budget_id: str, as_of: date | None = None) -> BudgetStatus:
        wanted = self.get(owner_id, budget_id)
        for item in self.statuses(owner_id, as_of):
            if item.budget.id == wanted.id:
                return item
        raise NotFoundError("Budget was not found.")

    def evaluate_for_owner(
        self, owner_id: str, now: datetime | None = None
    ) -> list[BudgetAlert]:
        """Persist at most one alert of each type per budget period.

        When one expense mutation moves spending across both the threshold and
        budget limit, OverBudget is emitted and Threshold is suppressed. If the
        threshold was crossed earlier, a later transition into OverBudget can
        still produce the higher-severity alert once.
        """
        timestamp = now or datetime.now().astimezone()
        generated: list[BudgetAlert] = []
        for budget in self._budgets.list_for_owner(owner_id):
            spent = self._expenses.total_for_budget(owner_id, budget)
            threshold_amount = budget.amount * Decimal(budget.alert_threshold) / Decimal(100)
            if spent >= budget.amount:
                # AT-21 uses 790 + 210 against a 1,000 budget and expects OverBudget at exactly 100%.
                # This intentionally follows that acceptance-test boundary despite the glossary using "exceeds".
                alert = self._budgets.add_alert_if_missing(
                    budget, BudgetAlertType.OVER_BUDGET, timestamp
                )
                if alert is not None:
                    generated.append(alert)
            elif spent >= threshold_amount:
                # An earlier OverBudget alert is more severe; do not downgrade it.
                if not self._budgets.has_alert(owner_id, budget.id, BudgetAlertType.OVER_BUDGET):
                    alert = self._budgets.add_alert_if_missing(
                        budget, BudgetAlertType.THRESHOLD, timestamp
                    )
                    if alert is not None:
                        generated.append(alert)
        return generated

    def evaluate_all(self, now: datetime | None = None) -> list[BudgetAlert]:
        """Periodic Time Scheduler entry point (UR-26 / UC-16)."""
        generated: list[BudgetAlert] = []
        for owner_id in self._budgets.list_owner_ids():
            generated.extend(self.evaluate_for_owner(owner_id, now))
        return generated

    def alerts(self, owner_id: str) -> list[BudgetAlert]:
        return self._budgets.list_alerts_for_owner(owner_id)

    @staticmethod
    def _build(
        owner_id: str, period_start: str | date, period_end: str | date,
        amount: str | Decimal, category: str | None, alert_threshold: str | int,
        budget_id: str | None = None,
    ) -> Budget:
        start = BudgetService._parse_date(period_start, "period_start")
        end = BudgetService._parse_date(period_end, "period_end")
        parsed_amount = BudgetService._parse_amount(amount, "amount")
        try:
            threshold = int(str(alert_threshold).strip())
        except (TypeError, ValueError) as exc:
            raise ValidationError("Alert threshold must be a whole number from 1 to 100.", "alert_threshold") from exc
        clean_category = (category or "").strip() or None
        if clean_category and len(clean_category) > 100:
            raise ValidationError("Category must be 100 characters or fewer.", "category")
        budget = Budget(
            id=budget_id or str(uuid4()), owner_id=owner_id,
            period_start=start, period_end=end, amount=parsed_amount,
            category=clean_category, alert_threshold=threshold, alert_generated=False,
        )
        try:
            budget.validate()
        except ValueError as exc:
            field = "period_end" if "end date" in str(exc).lower() else (
                "amount" if "budget" in str(exc).lower() else "alert_threshold"
            )
            raise ValidationError(str(exc), field) from exc
        return budget

    @staticmethod
    def _parse_amount(value: str | Decimal, field: str) -> Decimal:
        try:
            parsed = Decimal(str(value).strip())
        except (InvalidOperation, ValueError, AttributeError) as exc:
            raise ValidationError("Enter a valid numeric amount.", field) from exc
        if not parsed.is_finite() or parsed <= 0:
            raise ValidationError("Budget must be > 0", field)
        return parsed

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

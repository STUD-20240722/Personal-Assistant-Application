from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from app.domain_errors import NotFoundError, ValidationError
from app.models.enums import BudgetAlertType, BudgetState


START = date(2026, 12, 1)
END = date(2026, 12, 31)
NOW = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)


def make_budget(deps, amount="1000", category=None, threshold=80):
    return deps["budgets"].create(
        deps["owner"].id, START, END, amount, category, threshold
    )


def make_expense(deps, amount, category="Food", expense_date= date(2026, 12, 15)):
    return deps["expenses"].create(
        deps["owner"].id, amount, expense_date, category, now=NOW
    )


def test_at17_negative_budget_amount_is_rejected(finance_dependencies):
    deps = finance_dependencies
    with pytest.raises(ValidationError, match="Budget must be > 0"):
        make_budget(deps, amount="-50")


def test_budget_rejects_zero_and_non_finite_amounts(finance_dependencies):
    deps = finance_dependencies
    for amount in ("0", "NaN", "Infinity"):
        with pytest.raises(ValidationError):
            make_budget(deps, amount=amount)


def test_budget_threshold_must_be_between_one_and_one_hundred(finance_dependencies):
    deps = finance_dependencies
    for threshold in (0, 101, "not-a-number"):
        with pytest.raises(ValidationError):
            make_budget(deps, threshold=threshold)


def test_budget_period_end_must_not_precede_start(finance_dependencies):
    deps = finance_dependencies
    with pytest.raises(ValidationError, match="end date"):
        deps["budgets"].create(deps["owner"].id, END, START, "100")


def test_default_budget_threshold_is_eighty_percent(finance_dependencies):
    deps = finance_dependencies
    budget = deps["budgets"].create(deps["owner"].id, START, END, "500")
    assert budget.alert_threshold == 80


def test_only_one_budget_for_exact_period_and_category(finance_dependencies):
    deps = finance_dependencies
    make_budget(deps, category="Food")
    with pytest.raises(ValidationError, match="already exists"):
        make_budget(deps, category=" food ")


def test_budgets_can_share_period_when_categories_differ(finance_dependencies):
    deps = finance_dependencies
    food = make_budget(deps, category="Food")
    transport = make_budget(deps, category="Transport")
    all_categories = make_budget(deps, category=None)
    assert len(deps["budgets"].list(deps["owner"].id)) == 3
    assert food.id != transport.id != all_categories.id


def test_budget_crud_is_owner_scoped_and_delete_requires_confirmation(finance_dependencies):
    deps = finance_dependencies
    budget = make_budget(deps)
    with pytest.raises(NotFoundError):
        deps["budgets"].get(deps["other"].id, budget.id)
    with pytest.raises(ValidationError, match="confirm"):
        deps["budgets"].delete(deps["owner"].id, budget.id, False)
    deps["budgets"].delete(deps["owner"].id, budget.id, True)
    with pytest.raises(NotFoundError):
        deps["budgets"].get(deps["owner"].id, budget.id)


def test_budget_status_calculates_total_remaining_and_usage_at40_percent(finance_dependencies):
    deps = finance_dependencies
    budget = make_budget(deps, amount="1000")
    make_expense(deps, "250")
    make_expense(deps, "150", category="Transport")
    status = deps["budgets"].status(deps["owner"].id, budget.id, as_of=date(2026, 12, 15))
    assert status.total_expenses == Decimal("400")
    assert status.remaining == Decimal("600")
    assert status.usage_percentage == Decimal("40")
    assert status.state is BudgetState.ACTIVE


def test_category_budget_counts_only_matching_category(finance_dependencies):
    deps = finance_dependencies
    budget = make_budget(deps, amount="1000", category="Food")
    make_expense(deps, "400", category="Food")
    make_expense(deps, "700", category="Transport")
    status = deps["budgets"].status(deps["owner"].id, budget.id)
    assert status.total_expenses == Decimal("400")
    assert status.remaining == Decimal("600")


def test_all_category_budget_counts_every_category(finance_dependencies):
    deps = finance_dependencies
    budget = make_budget(deps, amount="1000", category=None)
    make_expense(deps, "200", category="Food")
    make_expense(deps, "300", category="Transport")
    status = deps["budgets"].status(deps["owner"].id, budget.id)
    assert status.total_expenses == Decimal("500")


def test_at18_expense_is_saved_and_budget_recalculated(finance_dependencies):
    deps = finance_dependencies
    budget = make_budget(deps, amount="1000")
    result = make_expense(deps, "50")
    assert result.expense.amount == Decimal("50")
    assert deps["budgets"].status(deps["owner"].id, budget.id).total_expenses == Decimal("50")


def test_expense_rejects_non_positive_non_numeric_and_non_finite_amounts(finance_dependencies):
    deps = finance_dependencies
    for amount in ("0", "-1", "NaN", "Infinity", "abc"):
        with pytest.raises(ValidationError):
            make_expense(deps, amount)


def test_expense_requires_category_and_valid_date(finance_dependencies):
    deps = finance_dependencies
    with pytest.raises(ValidationError, match="Category"):
        deps["expenses"].create(deps["owner"].id, "10", START, "  ")
    with pytest.raises(ValidationError, match="valid date"):
        deps["expenses"].create(deps["owner"].id, "10", "not-date", "Food")


def test_at19_expense_edit_recalculates_budget_totals(finance_dependencies):
    deps = finance_dependencies
    budget = make_budget(deps, amount="1000")
    original = make_expense(deps, "50").expense
    result = deps["expenses"].update(
        deps["owner"].id, original.id, "80", original.expense_date, original.category, "Updated"
    )
    assert result.expense.amount == Decimal("80")
    assert deps["budgets"].status(deps["owner"].id, budget.id).total_expenses == Decimal("80")


def test_expense_edit_to_new_period_recalculates_old_and_new_budget_totals(finance_dependencies):
    deps = finance_dependencies
    first = deps["budgets"].create(deps["owner"].id, START, END, "500", "Food")
    next_start, next_end = date(2027, 1, 1), date(2027, 1, 31)
    second = deps["budgets"].create(deps["owner"].id, next_start, next_end, "500", "Food")
    expense = make_expense(deps, "100").expense
    updated = deps["expenses"].update(
        deps["owner"].id, expense.id, "100", next_start, "Food"
    )
    assert updated.expense.expense_date == next_start
    assert deps["budgets"].status(deps["owner"].id, first.id).total_expenses == Decimal("0")
    assert deps["budgets"].status(deps["owner"].id, second.id).total_expenses == Decimal("100")


def test_expense_delete_requires_confirmation_and_recalculates(finance_dependencies):
    deps = finance_dependencies
    budget = make_budget(deps)
    expense = make_expense(deps, "125").expense
    with pytest.raises(ValidationError, match="confirm"):
        deps["expenses"].delete(deps["owner"].id, expense.id, False)
    deps["expenses"].delete(deps["owner"].id, expense.id, True)
    assert deps["budgets"].status(deps["owner"].id, budget.id).total_expenses == Decimal("0")


def test_expense_history_filtering_by_period_and_category(finance_dependencies):
    deps = finance_dependencies
    make_expense(deps, "50", "Food", date(2026, 12, 5))
    make_expense(deps, "30", "Transport", date(2026, 12, 6))
    make_expense(deps, "20", "Food", date(2026, 11, 6))
    items = deps["expenses"].list(
        deps["owner"].id, date(2026, 12, 1), date(2026, 12, 31), "food"
    )
    assert [item.amount for item in items] == [Decimal("50")]


def test_at20_remaining_budget_math_is_600_for_1000_less_400(finance_dependencies):
    deps = finance_dependencies
    budget = make_budget(deps, amount="1000")
    make_expense(deps, "400")
    status = deps["budgets"].status(deps["owner"].id, budget.id)
    assert status.remaining == Decimal("600")


def test_threshold_alert_fires_once_per_period(finance_dependencies):
    deps = finance_dependencies
    budget = make_budget(deps, amount="1000", threshold=80)
    first = make_expense(deps, "800")
    second = make_expense(deps, "10")
    assert [alert.alert_type for alert in first.alerts] == [BudgetAlertType.THRESHOLD]
    assert second.alerts == ()
    alerts = deps["budgets"].alerts(deps["owner"].id)
    assert len(alerts) == 1
    assert budget.alert_generated is False  # returned entity is not mutated by persistence
    assert deps["budget_repository"].find_by_id(deps["owner"].id, budget.id).alert_generated is True


def test_at21_direct_jump_to_budget_limit_generates_over_budget_only(finance_dependencies):
    deps = finance_dependencies
    make_budget(deps, amount="1000", threshold=80)
    make_expense(deps, "790")
    # Section 10 AT-21 uses +210 (exactly 1,000) and explicitly expects OverBudget.
    # Other definitions say "exceeds"; implementation follows the acceptance-test boundary.
    crossing = make_expense(deps, "210")
    assert [alert.alert_type for alert in crossing.alerts] == [BudgetAlertType.OVER_BUDGET]
    assert [alert.alert_type for alert in deps["budgets"].alerts(deps["owner"].id)] == [BudgetAlertType.OVER_BUDGET]


def test_over_budget_alert_is_deduplicated_on_repeated_evaluation(finance_dependencies):
    deps = finance_dependencies
    make_budget(deps, amount="1000", threshold=80)
    crossing = make_expense(deps, "1200")
    assert [a.alert_type for a in crossing.alerts] == [BudgetAlertType.OVER_BUDGET]
    assert deps["budgets"].evaluate_for_owner(deps["owner"].id, NOW) == []
    assert len(deps["budgets"].alerts(deps["owner"].id)) == 1


def test_over_budget_takes_priority_when_one_expense_crosses_both(finance_dependencies):
    deps = finance_dependencies
    make_budget(deps, amount="1000", threshold=80)
    result = make_expense(deps, "1001")
    assert len(result.alerts) == 1
    assert result.alerts[0].alert_type is BudgetAlertType.OVER_BUDGET
    assert not deps["budget_repository"].has_alert(
        deps["owner"].id, result.alerts[0].budget_id, BudgetAlertType.THRESHOLD
    )


def test_later_transition_from_threshold_to_over_budget_emits_higher_severity_alert(finance_dependencies):
    deps = finance_dependencies
    make_budget(deps, amount="1000", threshold=80)
    first = make_expense(deps, "800")
    second = make_expense(deps, "201")
    assert [a.alert_type for a in first.alerts] == [BudgetAlertType.THRESHOLD]
    assert [a.alert_type for a in second.alerts] == [BudgetAlertType.OVER_BUDGET]
    assert {a.alert_type for a in deps["budgets"].alerts(deps["owner"].id)} == {
        BudgetAlertType.THRESHOLD, BudgetAlertType.OVER_BUDGET
    }


def test_editing_budget_resets_alerts_and_re_evaluates(finance_dependencies):
    deps = finance_dependencies
    budget = make_budget(deps, amount="1000", threshold=80)
    make_expense(deps, "850")
    assert len(deps["budgets"].alerts(deps["owner"].id)) == 1
    updated = deps["budgets"].update(
        deps["owner"].id, budget.id, START, END, "900", None, 80
    )
    assert updated.alert_generated is False
    assert len(deps["budgets"].alerts(deps["owner"].id)) == 1
    assert deps["budgets"].alerts(deps["owner"].id)[0].alert_type is BudgetAlertType.THRESHOLD


def test_deleting_budget_retains_expenses_as_unbudgeted_records(finance_dependencies):
    deps = finance_dependencies
    budget = make_budget(deps, amount="500")
    expense = make_expense(deps, "125").expense
    deps["budgets"].delete(deps["owner"].id, budget.id, True)
    retained = deps["expenses"].get(deps["owner"].id, expense.id)
    assert retained.amount == Decimal("125")
    assert deps["budgets"].statuses(deps["owner"].id) == []


def test_expense_and_budget_reads_are_owner_scoped(finance_dependencies):
    deps = finance_dependencies
    budget = make_budget(deps)
    expense = make_expense(deps, "50").expense
    assert deps["budgets"].list(deps["other"].id) == []
    assert deps["expenses"].list(deps["other"].id) == []
    with pytest.raises(NotFoundError):
        deps["budgets"].get(deps["other"].id, budget.id)
    with pytest.raises(NotFoundError):
        deps["expenses"].get(deps["other"].id, expense.id)


def test_budget_alert_history_is_private_to_owner(finance_dependencies):
    deps = finance_dependencies
    make_budget(deps, amount="100")
    make_expense(deps, "100")
    assert len(deps["budgets"].alerts(deps["owner"].id)) == 1
    assert deps["budgets"].alerts(deps["other"].id) == []


def test_expense_total_rejects_reversed_date_range(finance_dependencies):
    deps = finance_dependencies
    with pytest.raises(ValidationError, match="End date"):
        deps["expenses"].total(deps["owner"].id, END, START)

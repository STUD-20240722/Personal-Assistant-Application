"""Flask route tests for UC-12 to UC-16; skipped when Flask is unavailable."""

from pathlib import Path

import pytest

pytest.importorskip("flask")

from app.factory import create_app  # noqa: E402


@pytest.fixture
def finance_web_client(tmp_path: Path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-finance-secret",
        "DATABASE_PATH": str(tmp_path / "finance_web.db"),
    })
    client = app.test_client()
    client.post("/register", data={
        "email": "finance-web@example.com",
        "display_name": "Finance Web User",
        "password": "FinanceWeb123",
        "confirm_password": "FinanceWeb123",
    })
    return client, app


def test_finance_pages_require_login_and_render(finance_web_client):
    client, _ = finance_web_client
    assert client.get("/finance").status_code == 200
    assert client.get("/finance/budgets").status_code == 200
    assert client.get("/finance/expenses").status_code == 200
    assert client.get("/finance/status").status_code == 200
    client.post("/logout")
    assert client.get("/finance").status_code == 302
    assert client.get("/finance/budgets").status_code == 302


def test_at17_invalid_budget_amount_is_shown_on_budget_form(finance_web_client):
    client, _ = finance_web_client
    response = client.post("/finance/budgets", data={
        "period_start": "2026-12-01", "period_end": "2026-12-31",
        "amount": "-50", "category": "", "alert_threshold": "80",
    })
    assert response.status_code == 200
    assert b"Budget must be &gt; 0" in response.data or b"Budget must be > 0" in response.data
    assert b"Save budget" in response.data


def test_at18_create_expense_and_budget_status_recalculate(finance_web_client):
    client, app = finance_web_client
    client.post("/finance/budgets", data={
        "period_start": "2026-12-01", "period_end": "2026-12-31",
        "amount": "1000", "category": "", "alert_threshold": "80",
    })
    created = client.post("/finance/expenses", data={
        "amount": "50", "expense_date": "2026-12-15",
        "category": "Food", "description": "Lunch",
    }, follow_redirects=True)
    assert created.status_code == 200
    assert b"Lunch" in created.data
    user = app.extensions["user_repository"].find_by_email("finance-web@example.com")
    budget = app.extensions["budget_service"].list(user.id)[0]
    status = app.extensions["budget_service"].status(user.id, budget.id)
    assert str(status.total_expenses) == "50"


def test_at19_edit_expense_updates_budget_totals(finance_web_client):
    client, app = finance_web_client
    client.post("/finance/budgets", data={
        "period_start": "2026-12-01", "period_end": "2026-12-31",
        "amount": "1000", "category": "", "alert_threshold": "80",
    })
    client.post("/finance/expenses", data={
        "amount": "50", "expense_date": "2026-12-15",
        "category": "Food", "description": "Lunch",
    })
    user = app.extensions["user_repository"].find_by_email("finance-web@example.com")
    expense = app.extensions["expense_service"].list(user.id)[0]
    response = client.post(f"/finance/expenses/{expense.id}/edit", data={
        "amount": "80", "expense_date": "2026-12-15",
        "category": "Food", "description": "Updated lunch",
    }, follow_redirects=True)
    assert response.status_code == 200
    budget = app.extensions["budget_service"].list(user.id)[0]
    assert app.extensions["budget_service"].status(user.id, budget.id).total_expenses == 80


def test_at21_over_budget_priority_is_shown_in_finance_alerts(finance_web_client):
    client, app = finance_web_client
    client.post("/finance/budgets", data={
        "period_start": "2026-12-01", "period_end": "2026-12-31",
        "amount": "1000", "category": "", "alert_threshold": "80",
    })
    client.post("/finance/expenses", data={
        "amount": "790", "expense_date": "2026-12-15", "category": "Food",
    })
    response = client.post("/finance/expenses", data={
        "amount": "210", "expense_date": "2026-12-15", "category": "Food",
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b"Over-budget alert" in response.data
    user = app.extensions["user_repository"].find_by_email("finance-web@example.com")
    alerts = app.extensions["budget_service"].alerts(user.id)
    assert len(alerts) == 1
    assert alerts[0].alert_type.value == "OverBudget"


def test_deleting_budget_keeps_expense_visible(finance_web_client):
    client, app = finance_web_client
    client.post("/finance/budgets", data={
        "period_start": "2026-12-01", "period_end": "2026-12-31",
        "amount": "1000", "category": "", "alert_threshold": "80",
    })
    client.post("/finance/expenses", data={
        "amount": "25", "expense_date": "2026-12-15", "category": "Food",
    })
    user = app.extensions["user_repository"].find_by_email("finance-web@example.com")
    budget = app.extensions["budget_service"].list(user.id)[0]
    deleted = client.post(
        f"/finance/budgets/{budget.id}/delete",
        data={"confirmed": "yes"}, follow_redirects=True,
    )
    assert deleted.status_code == 200
    expense_history = client.get("/finance/expenses")
    assert b"Food" in expense_history.data
    assert b"25.00 EGP" in expense_history.data

"""Final Flask route checks for UC-17, UC-18, AT-22, AT-23, AT-24 and AT-25."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

pytest.importorskip("flask")

from app.factory import create_app  # noqa: E402


@pytest.fixture
def overview_web_client(tmp_path: Path):
    database_path = tmp_path / "overview_web.db"
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-overview-secret",
        "DATABASE_PATH": str(database_path),
    })
    client = app.test_client()
    client.post("/register", data={
        "email": "overview-web@example.com",
        "display_name": "Overview Web User",
        "password": "OverviewWeb123",
        "confirm_password": "OverviewWeb123",
    })
    return client, app, database_path


def _owner(app):
    return app.extensions["user_repository"].find_by_email("overview-web@example.com")


def test_at22_dashboard_renders_all_four_live_sections(overview_web_client):
    client, app, _ = overview_web_client
    owner_id = _owner(app).id
    now = datetime.now().astimezone()
    appointments = app.extensions["appointment_service"]
    tasks = app.extensions["task_service"]
    events = app.extensions["event_service"]
    goals = app.extensions["goal_service"]
    budgets = app.extensions["budget_service"]
    expenses = app.extensions["expense_service"]

    start = now + timedelta(days=1)
    assert appointments.create(
        owner_id, "Dashboard study group", start, start + timedelta(hours=1)
    ).saved
    assert tasks.create(
        owner_id, "Dashboard assignment", now + timedelta(days=2), priority="High"
    ).saved
    events.create(owner_id, "Dashboard birthday", now + timedelta(days=1, hours=2))
    goal = goals.create(owner_id, "Dashboard goal", "100", None)
    goals.add_progress(owner_id, goal.id, "50")
    today = now.date()
    budgets.create(
        owner_id, today.replace(day=1), (today.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1),
        "1000", None, 80,
    )
    expenses.create(owner_id, "200", today, "Food")

    response = client.get("/dashboard")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "Upcoming appointments &amp; events" in body or "Upcoming appointments & events" in body
    assert "Dashboard study group" in body
    assert "Dashboard birthday" in body
    assert "Dashboard assignment" in body
    assert "Dashboard goal" in body
    assert "Budget status" in body
    assert "200.00 EGP" in body


def test_at23_summary_filters_expenses_to_selected_month(overview_web_client):
    client, app, _ = overview_web_client
    owner_id = _owner(app).id
    expenses = app.extensions["expense_service"]
    expenses.create(owner_id, "300", "2026-11-12", "Food")
    expenses.create(owner_id, "50", "2026-12-02", "Food")
    expenses.create(owner_id, "25", "2026-12-03", "Transport")

    response = client.get(
        "/summaries?start_date=2026-12-01&end_date=2026-12-31"
    )

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "75.00" in body
    assert "300.00 EGP" not in body
    assert "No results for the selected filters" not in body


def test_at24_data_survives_application_recreation(overview_web_client):
    client, app, database_path = overview_web_client
    owner_id = _owner(app).id
    app.extensions["expense_service"].create(
        owner_id, "125", "2026-12-15", "Transport", "Persisted trip"
    )

    # A new Flask application and Database adapter simulate an application restart.
    restarted_app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-overview-secret",
        "DATABASE_PATH": str(database_path),
    })
    restarted_client = restarted_app.test_client()
    login = restarted_client.post("/login", data={
        "email": "overview-web@example.com", "password": "OverviewWeb123",
    })
    assert login.status_code == 302

    response = restarted_client.get("/finance/expenses")
    assert response.status_code == 200
    assert b"Persisted trip" in response.data
    assert b"125.00 EGP" in response.data


def test_at25_invalid_expense_keeps_other_valid_form_values(overview_web_client):
    client, _, _ = overview_web_client
    response = client.post("/finance/expenses", data={
        "amount": "-10",
        "expense_date": "2026-12-15",
        "category": "Food",
        "description": "Keep this description",
    })

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert 'value="-10"' in body
    assert 'value="2026-12-15"' in body
    assert 'value="Food"' in body
    assert "Keep this description" in body
    assert "Expense amount must be greater than zero." in body


def test_dashboard_and_summaries_require_authentication(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-overview-secret",
        "DATABASE_PATH": str(tmp_path / "anonymous_overview.db"),
    })
    client = app.test_client()
    assert client.get("/dashboard").status_code == 302
    assert client.get("/summaries").status_code == 302

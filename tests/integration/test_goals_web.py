"""Flask integration checks for UC-08 and UC-09; skipped without Flask."""

from pathlib import Path

import pytest

pytest.importorskip("flask")

from app.factory import create_app  # noqa: E402


@pytest.fixture

def goal_web_client(tmp_path: Path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-goal-secret",
        "DATABASE_PATH": str(tmp_path / "goals_web.db"),
    })
    client = app.test_client()
    client.post("/register", data={
        "email": "goals-web@example.com",
        "display_name": "Goal Web User",
        "password": "GoalWeb123",
        "confirm_password": "GoalWeb123",
    })
    return client, app


def test_goal_page_and_create_render(goal_web_client):
    client, _ = goal_web_client
    response = client.get("/goals")
    assert response.status_code == 200
    assert b"Your goals" in response.data

    created = client.post("/goals", data={
        "title": "Read 100 pages",
        "target_value": "100",
        "target_date": "",
        "description": "Daily reading goal",
    }, follow_redirects=True)
    assert created.status_code == 200
    assert b"Read 100 pages" in created.data


def test_at14_progress_50_of_100_displays_50_percent(goal_web_client):
    client, app = goal_web_client
    client.post("/goals", data={"title": "AT-14", "target_value": "100"})
    user = app.extensions["user_repository"].find_by_email("goals-web@example.com")
    goal = app.extensions["goal_repository"].list_for_owner(user.id)[0]

    response = client.post(
        f"/goals/{goal.id}/progress", data={"amount": "50"}, follow_redirects=True
    )
    assert response.status_code == 200
    assert b"50%" in response.data
    assert app.extensions["goal_service"].get(user.id, goal.id).current_progress == 50


def test_goal_completion_requires_user_confirmation(goal_web_client):
    client, app = goal_web_client
    client.post("/goals", data={"title": "Complete me", "target_value": "100"})
    user = app.extensions["user_repository"].find_by_email("goals-web@example.com")
    goal = app.extensions["goal_repository"].list_for_owner(user.id)[0]

    response = client.post(
        f"/goals/{goal.id}/progress", data={"amount": "100"}, follow_redirects=True
    )
    assert b"Confirm completion" in response.data
    assert b"Pending completion" in response.data

    response = client.post(
        f"/goals/{goal.id}/completion", data={"decision": "confirm"}, follow_redirects=True
    )
    assert b"Goal completed" in response.data
    assert app.extensions["goal_service"].get(user.id, goal.id).status.value == "Completed"


def test_at13_delete_goal_removes_progress_history(goal_web_client):
    client, app = goal_web_client
    client.post("/goals", data={"title": "Delete me", "target_value": "100"})
    user = app.extensions["user_repository"].find_by_email("goals-web@example.com")
    goal = app.extensions["goal_repository"].list_for_owner(user.id)[0]
    client.post(f"/goals/{goal.id}/progress", data={"amount": "20"})

    deleted = client.post(
        f"/goals/{goal.id}/delete", data={"confirmed": "yes"}, follow_redirects=True
    )
    assert deleted.status_code == 200
    assert b"No goals yet" in deleted.data
    with app.extensions["database"].connection() as connection:
        count = connection.execute(
            "SELECT COUNT(*) AS count FROM goal_progress WHERE goal_id = ?", (goal.id,)
        ).fetchone()["count"]
    assert count == 0

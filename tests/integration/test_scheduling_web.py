"""Flask route/integration checks; skipped in environments without Flask installed."""

from pathlib import Path

import pytest

pytest.importorskip("flask")

from app.factory import create_app  # noqa: E402


@pytest.fixture
def web_client(tmp_path: Path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret-key",
        "DATABASE_PATH": str(tmp_path / "web.db"),
    })
    return app.test_client(), app


def register(client, email="web@example.com"):
    response = client.post("/register", data={
        "email": email,
        "display_name": "Web User",
        "password": "WebUser123",
        "confirm_password": "WebUser123",
    }, follow_redirects=True)
    assert response.status_code == 200
    return response


def test_scheduling_pages_render_after_login(web_client):
    client, _ = web_client
    register(client)
    assert client.get("/appointments").status_code == 200
    assert client.get("/tasks").status_code == 200
    assert client.get("/appointments?view=calendar").status_code == 200


def test_appointment_conflict_requires_explicit_override(web_client):
    client, app = web_client
    register(client)
    common = {
        "device_timezone_offset": "-120",
        "start_time": "2026-12-20T10:00",
        "end_time": "2026-12-20T11:00",
    }
    first = {**common, "title": "First appointment"}
    client.post("/appointments", data=first, follow_redirects=True)

    second = {
        **common,
        "title": "Overlapping appointment",
        "start_time": "2026-12-20T10:30",
        "end_time": "2026-12-20T11:30",
    }
    warning = client.post("/appointments", data=second)
    assert warning.status_code == 200
    assert b"Potential scheduling conflict" in warning.data
    repository = app.extensions["appointment_repository"]
    user = app.extensions["user_repository"].find_by_email("web@example.com")
    assert len(repository.list_for_owner(user.id)) == 1

    override = client.post(
        "/appointments", data={**second, "confirm_conflict": "1"}, follow_redirects=True
    )
    assert override.status_code == 200
    assert len(repository.list_for_owner(user.id)) == 2


def test_task_conflict_warning_can_be_cancelled_without_losing_form_values(web_client):
    client, app = web_client
    register(client)
    client.post("/appointments", data={
        "title": "Study group",
        "start_time": "2026-12-20T10:00",
        "end_time": "2026-12-20T11:00",
        "device_timezone_offset": "-120",
    })
    task_data = {
        "title": "Submit assignment",
        "due_date": "2026-12-20T10:30",
        "priority": "High",
        "status": "Not Started",
        "device_timezone_offset": "-120",
    }
    warning = client.post("/tasks", data=task_data)
    assert b"Potential scheduling conflict" in warning.data

    cancelled = client.post("/tasks", data={**task_data, "cancel_conflict": "1"})
    assert b"Submit assignment" in cancelled.data
    user = app.extensions["user_repository"].find_by_email("web@example.com")
    assert app.extensions["task_repository"].list_for_owner(user.id) == []

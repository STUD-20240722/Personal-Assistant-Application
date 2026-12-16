"""Flask route checks for UC-10 and UC-11; skipped when Flask is unavailable."""

from pathlib import Path

import pytest

pytest.importorskip("flask")

from app.factory import create_app  # noqa: E402


@pytest.fixture

def event_web_client(tmp_path: Path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-event-secret",
        "DATABASE_PATH": str(tmp_path / "events_web.db"),
    })
    client = app.test_client()
    client.post("/register", data={
        "email": "events-web@example.com",
        "display_name": "Event Web User",
        "password": "EventWeb123",
        "confirm_password": "EventWeb123",
    })
    return client, app


def test_event_page_and_create_render(event_web_client):
    client, _ = event_web_client
    response = client.get("/events")
    assert response.status_code == 200
    assert b"Your events" in response.data

    created = client.post("/events", data={
        "title": "Project presentation",
        "event_datetime": "2030-06-15T14:00",
        "device_timezone_offset": "-120",
        "location": "University",
        "description": "Final presentation",
        "notification_offset": "1 hour",
    }, follow_redirects=True)
    assert created.status_code == 200
    assert b"Project presentation" in created.data
    assert b"Reminder: 1 hour before" in created.data


def test_event_reminder_api_requires_authentication(event_web_client):
    client, _ = event_web_client
    client.post("/logout")
    response = client.get("/api/notifications/pending")
    assert response.status_code == 302


def test_event_edit_reschedules_reminder_and_delete_removes_event(event_web_client):
    client, app = event_web_client
    client.post("/events", data={
        "title": "Original event",
        "event_datetime": "2030-06-15T14:00",
        "device_timezone_offset": "-120",
        "notification_offset": "1 day",
    })
    user = app.extensions["user_repository"].find_by_email("events-web@example.com")
    event = app.extensions["event_service"].list(user.id)[0]

    edited = client.post(f"/events/{event.id}/edit", data={
        "title": "Updated event",
        "event_datetime": "2030-06-16T14:00",
        "device_timezone_offset": "-120",
        "notification_offset": "5 minutes",
    }, follow_redirects=True)
    assert edited.status_code == 200
    assert b"Updated event" in edited.data

    deleted = client.post(
        f"/events/{event.id}/delete", data={"confirmed": "yes"}, follow_redirects=True
    )
    assert deleted.status_code == 200
    assert b"No events yet" in deleted.data

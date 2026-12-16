from datetime import datetime, timedelta, timezone

import pytest

from app.domain_errors import NotFoundError, ValidationError
from app.infrastructure.database import Database
from app.models.enums import NotificationOffset
from app.repositories.sqlite_event_repository import SQLiteEventRepository
from app.repositories.sqlite_notification_repository import SQLiteNotificationRepository
from app.repositories.sqlite_user_repository import SQLiteUserRepository
from app.infrastructure.password_hasher import PBKDF2PasswordHasher
from app.services.auth_service import AuthService
from app.services.event_service import EventService
from app.services.notification_service import NotificationService


@pytest.fixture

def event_dependencies(tmp_path):
    database = Database(tmp_path / "events.db")
    database.initialize()
    users = SQLiteUserRepository(database)
    auth = AuthService(users, PBKDF2PasswordHasher())
    owner = auth.register("events-owner@example.com", "EventsOwner123", "Events Owner")
    other = auth.register("events-other@example.com", "EventsOther123", "Other Owner")
    event_repository = SQLiteEventRepository(database)
    notification_repository = SQLiteNotificationRepository(database)
    return {
        "database": database,
        "owner": owner,
        "other": other,
        "event_repository": event_repository,
        "notification_repository": notification_repository,
        "events": EventService(event_repository),
        "notifications": NotificationService(notification_repository),
    }


def test_at15_create_event_persists_event_and_optional_reminder(event_dependencies):
    deps = event_dependencies
    event_time = datetime(2030, 5, 20, 19, 0, tzinfo=timezone.utc)
    result = deps["events"].create(
        deps["owner"].id, "Birthday dinner", event_time,
        location="Family house", description="Bring cake",
        notification_offset=NotificationOffset.ONE_HOUR,
        now=datetime(2030, 5, 1, tzinfo=timezone.utc),
    )

    assert result.event.title == "Birthday dinner"
    assert result.past_event_warning is False
    stored = deps["events"].get(deps["owner"].id, result.event.id)
    assert stored.event_datetime == event_time
    assert stored.notification_offset is NotificationOffset.ONE_HOUR

    with deps["database"].connection() as connection:
        reminder = connection.execute(
            "SELECT * FROM notifications WHERE event_id = ? AND status = 'Scheduled'",
            (result.event.id,),
        ).fetchone()
    assert reminder is not None
    assert reminder["offset_minutes"] == 60
    assert datetime.fromisoformat(reminder["scheduled_for"]) == event_time - timedelta(hours=1)


def test_event_without_reminder_does_not_create_notification(event_dependencies):
    deps = event_dependencies
    result = deps["events"].create(
        deps["owner"].id, "Study session",
        datetime(2030, 5, 20, 19, 0, tzinfo=timezone.utc),
    )
    with deps["database"].connection() as connection:
        count = connection.execute(
            "SELECT COUNT(*) AS n FROM notifications WHERE event_id = ?", (result.event.id,)
        ).fetchone()["n"]
    assert count == 0


def test_edit_event_reschedules_and_cancels_old_reminder(event_dependencies):
    deps = event_dependencies
    old_time = datetime(2030, 5, 20, 19, 0, tzinfo=timezone.utc)
    created = deps["events"].create(
        deps["owner"].id, "Birthday", old_time,
        notification_offset=NotificationOffset.ONE_HOUR,
        now=datetime(2030, 5, 1, tzinfo=timezone.utc),
    ).event
    new_time = old_time + timedelta(days=2)
    updated = deps["events"].update(
        deps["owner"].id, created.id, "Birthday moved", new_time,
        notification_offset=NotificationOffset.FIVE_MINUTES,
        now=datetime(2030, 5, 1, tzinfo=timezone.utc),
    ).event

    assert updated.title == "Birthday moved"
    with deps["database"].connection() as connection:
        rows = connection.execute(
            "SELECT status, offset_minutes, scheduled_for FROM notifications WHERE event_id = ? ORDER BY rowid",
            (created.id,),
        ).fetchall()
    assert [row["status"] for row in rows] == ["Cancelled", "Scheduled"]
    assert rows[1]["offset_minutes"] == 5
    assert datetime.fromisoformat(rows[1]["scheduled_for"]) == new_time - timedelta(minutes=5)


def test_remove_reminder_on_event_edit_cancels_scheduled_reminder(event_dependencies):
    deps = event_dependencies
    created = deps["events"].create(
        deps["owner"].id, "Meeting", datetime(2030, 6, 1, 10, tzinfo=timezone.utc),
        notification_offset=NotificationOffset.ONE_DAY,
        now=datetime(2030, 5, 1, tzinfo=timezone.utc),
    ).event
    deps["events"].update(
        deps["owner"].id, created.id, created.title, created.event_datetime,
        notification_offset=NotificationOffset.NONE,
        now=datetime(2030, 5, 1, tzinfo=timezone.utc),
    )
    with deps["database"].connection() as connection:
        rows = connection.execute(
            "SELECT status FROM notifications WHERE event_id = ?", (created.id,)
        ).fetchall()
    assert [row["status"] for row in rows] == ["Cancelled"]


def test_event_delete_requires_confirmation_and_cascades_reminders(event_dependencies):
    deps = event_dependencies
    created = deps["events"].create(
        deps["owner"].id, "Delete me", datetime(2030, 6, 1, 10, tzinfo=timezone.utc),
        notification_offset=NotificationOffset.ONE_HOUR,
        now=datetime(2030, 5, 1, tzinfo=timezone.utc),
    ).event
    with pytest.raises(ValidationError):
        deps["events"].delete(deps["owner"].id, created.id, confirmed=False)
    deps["events"].delete(deps["owner"].id, created.id, confirmed=True)
    with deps["database"].connection() as connection:
        event_count = connection.execute("SELECT COUNT(*) n FROM events WHERE id = ?", (created.id,)).fetchone()["n"]
        reminder_count = connection.execute("SELECT COUNT(*) n FROM notifications WHERE event_id = ?", (created.id,)).fetchone()["n"]
    assert event_count == 0
    assert reminder_count == 0


def test_event_ownership_is_enforced_for_reads_and_deletes(event_dependencies):
    deps = event_dependencies
    created = deps["events"].create(
        deps["owner"].id, "Private event", datetime(2030, 6, 1, 10, tzinfo=timezone.utc)
    ).event
    with pytest.raises(NotFoundError):
        deps["events"].get(deps["other"].id, created.id)
    with pytest.raises(NotFoundError):
        deps["events"].delete(deps["other"].id, created.id, confirmed=True)
    assert deps["events"].get(deps["owner"].id, created.id).title == "Private event"


def test_scheduler_fires_due_reminder_once_and_exposes_it_as_unread(event_dependencies):
    deps = event_dependencies
    now = datetime(2030, 5, 20, 18, 0, tzinfo=timezone.utc)
    event = deps["events"].create(
        deps["owner"].id, "One hour reminder", now + timedelta(hours=1),
        notification_offset=NotificationOffset.ONE_HOUR,
        now=now - timedelta(days=2),
    ).event

    fired = deps["notifications"].process_due_notifications(now)
    assert len(fired) == 1
    assert fired[0].event_id == event.id
    assert fired[0].status == "Fired"
    assert len(deps["notifications"].process_due_notifications(now + timedelta(seconds=5))) == 0
    unread = deps["notifications"].pending_for_owner(deps["owner"].id)
    assert len(unread) == 1
    assert unread[0].event_title == "One hour reminder"

    assert deps["notifications"].mark_read(deps["owner"].id, unread[0].id) is True
    assert deps["notifications"].pending_for_owner(deps["owner"].id) == []


def test_notifications_are_scoped_to_their_owner(event_dependencies):
    deps = event_dependencies
    now = datetime(2030, 5, 20, 18, 0, tzinfo=timezone.utc)
    deps["events"].create(
        deps["owner"].id, "Owner reminder", now + timedelta(minutes=5),
        notification_offset=NotificationOffset.FIVE_MINUTES,
        now=now - timedelta(days=1),
    )
    deps["notifications"].process_due_notifications(now)
    assert deps["notifications"].pending_for_owner(deps["other"].id) == []
    owner_items = deps["notifications"].pending_for_owner(deps["owner"].id)
    assert len(owner_items) == 1
    assert deps["notifications"].mark_read(deps["other"].id, owner_items[0].id) is False


def test_event_past_date_produces_warning_but_is_saved(event_dependencies):
    deps = event_dependencies
    now = datetime(2030, 5, 20, 18, 0, tzinfo=timezone.utc)
    result = deps["events"].create(
        deps["owner"].id, "Past event", now - timedelta(days=1), now=now
    )
    assert result.past_event_warning is True
    assert deps["events"].get(deps["owner"].id, result.event.id).title == "Past event"


def test_invalid_event_and_notification_offset_are_rejected(event_dependencies):
    deps = event_dependencies
    now = datetime(2030, 5, 20, 18, 0, tzinfo=timezone.utc)
    with pytest.raises(ValidationError):
        deps["events"].create(deps["owner"].id, "   ", now)
    with pytest.raises(ValidationError):
        deps["events"].create(
            deps["owner"].id, "Bad reminder", now, notification_offset="2 hours"
        )

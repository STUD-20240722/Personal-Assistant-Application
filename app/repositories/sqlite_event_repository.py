"""SQLite event repository; event and reminder changes share one transaction."""

from __future__ import annotations

import sqlite3
from datetime import timedelta
from uuid import uuid4

from app.domain_errors import NotFoundError
from app.infrastructure.database import Database
from app.infrastructure.time_utils import parse_device_datetime, serialize_device_datetime
from app.models.enums import NotificationOffset
from app.models.event import Event
from app.repositories.ports import EventRepositoryPort


class SQLiteEventRepository(EventRepositoryPort):
    def __init__(self, database: Database):
        self._database = database

    @staticmethod
    def _to_event(row: sqlite3.Row | None) -> Event | None:
        if row is None:
            return None
        return Event(
            id=row["id"],
            owner_id=row["owner_id"],
            title=row["title"],
            event_datetime=parse_device_datetime(row["event_datetime"]),
            location=row["location"],
            description=row["description"],
            notification_offset=NotificationOffset(row["notification_offset"]),
        )

    @staticmethod
    def _replace_reminder(connection: sqlite3.Connection, event: Event) -> None:
        # Exactly one active reminder is allowed per event. Old scheduled reminders
        # are retained as Cancelled for auditability; fired reminders remain intact.
        connection.execute(
            """UPDATE notifications SET status = 'Cancelled'
               WHERE owner_id = ? AND event_id = ? AND status = 'Scheduled'""",
            (event.owner_id, event.id),
        )
        if event.notification_offset is NotificationOffset.NONE:
            return
        notification_id = str(uuid4())
        scheduled_for = event.event_datetime - timedelta(minutes=event.notification_offset.minutes)
        connection.execute(
            """INSERT INTO notifications
               (id, owner_id, event_id, scheduled_for, offset_minutes, status)
               VALUES (?, ?, ?, ?, ?, 'Scheduled')""",
            (
                notification_id,
                event.owner_id,
                event.id,
                serialize_device_datetime(scheduled_for),
                event.notification_offset.minutes,
            ),
        )

    def add(self, event: Event) -> Event:
        with self._database.connection() as connection:
            connection.execute(
                """INSERT INTO events
                   (id, owner_id, title, event_datetime, location, description, notification_offset)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    event.id, event.owner_id, event.title,
                    serialize_device_datetime(event.event_datetime),
                    event.location, event.description, event.notification_offset.value,
                ),
            )
            self._replace_reminder(connection, event)
        return event

    def find_by_id(self, owner_id: str, event_id: str) -> Event | None:
        with self._database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM events WHERE id = ? AND owner_id = ?",
                (event_id, owner_id),
            ).fetchone()
        return self._to_event(row)

    def list_for_owner(self, owner_id: str) -> list[Event]:
        with self._database.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM events WHERE owner_id = ? ORDER BY event_datetime, title COLLATE NOCASE",
                (owner_id,),
            ).fetchall()
        return [self._to_event(row) for row in rows if row is not None]

    def update(self, event: Event) -> Event:
        with self._database.connection() as connection:
            cursor = connection.execute(
                """UPDATE events SET title = ?, event_datetime = ?, location = ?,
                   description = ?, notification_offset = ? WHERE id = ? AND owner_id = ?""",
                (
                    event.title, serialize_device_datetime(event.event_datetime),
                    event.location, event.description, event.notification_offset.value,
                    event.id, event.owner_id,
                ),
            )
            if cursor.rowcount != 1:
                raise NotFoundError("Event was not found.")
            self._replace_reminder(connection, event)
        return event

    def delete(self, owner_id: str, event_id: str) -> None:
        with self._database.connection() as connection:
            # Mark scheduled reminders cancelled before deleting the event. The FK
            # then removes event-owned reminder rows with the event (BR-08 behavior).
            connection.execute(
                """UPDATE notifications SET status = 'Cancelled'
                   WHERE owner_id = ? AND event_id = ? AND status = 'Scheduled'""",
                (owner_id, event_id),
            )
            cursor = connection.execute(
                "DELETE FROM events WHERE id = ? AND owner_id = ?",
                (event_id, owner_id),
            )
            if cursor.rowcount != 1:
                raise NotFoundError("Event was not found.")

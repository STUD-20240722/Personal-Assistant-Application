"""SQLite repository for the local Time Scheduler and in-app notifications."""

from __future__ import annotations

import sqlite3
from datetime import datetime

from app.infrastructure.database import Database
from app.infrastructure.time_utils import parse_device_datetime, serialize_device_datetime
from app.models.notification import EventReminder
from app.repositories.ports import NotificationRepositoryPort


class SQLiteNotificationRepository(NotificationRepositoryPort):
    def __init__(self, database: Database):
        self._database = database

    @staticmethod
    def _to_reminder(row: sqlite3.Row) -> EventReminder:
        return EventReminder(
            id=row["id"], owner_id=row["owner_id"], event_id=row["event_id"],
            event_title=row["event_title"],
            event_datetime=parse_device_datetime(row["event_datetime"]),
            scheduled_for=parse_device_datetime(row["scheduled_for"]),
            offset_minutes=int(row["offset_minutes"]), status=row["status"],
            fired_at=parse_device_datetime(row["fired_at"]) if row["fired_at"] else None,
            read_at=parse_device_datetime(row["read_at"]) if row["read_at"] else None,
        )

    @staticmethod
    def _select_sql(where_clause: str) -> str:
        return f"""SELECT n.*, e.title AS event_title, e.event_datetime
                  FROM notifications n
                  JOIN events e ON e.id = n.event_id AND e.owner_id = n.owner_id
                  WHERE {where_clause}"""

    def claim_due(self, now: datetime) -> list[EventReminder]:
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("Scheduler time must include a time-zone offset.")
        now_text = serialize_device_datetime(now)
        claimed: list[EventReminder] = []
        with self._database.connection() as connection:
            # Parse aware timestamps before comparing. ISO strings with different
            # UTC offsets cannot safely be ordered lexicographically.
            rows = connection.execute(
                self._select_sql("n.status = 'Scheduled'") + " ORDER BY n.id"
            ).fetchall()
            for row in rows:
                scheduled_for = parse_device_datetime(row["scheduled_for"])
                if scheduled_for > now:
                    continue
                # The conditional update lets only one scheduler instance claim
                # the reminder, preventing duplicate delivery by concurrent workers.
                cursor = connection.execute(
                    """UPDATE notifications SET status = 'Fired', fired_at = ?
                       WHERE id = ? AND status = 'Scheduled'""",
                    (now_text, row["id"]),
                )
                if cursor.rowcount == 1:
                    refreshed = connection.execute(
                        self._select_sql("n.id = ?"), (row["id"],)
                    ).fetchone()
                    if refreshed is not None:
                        claimed.append(self._to_reminder(refreshed))
        return claimed

    def list_unread_for_owner(self, owner_id: str) -> list[EventReminder]:
        with self._database.connection() as connection:
            rows = connection.execute(
                self._select_sql(
                    "n.owner_id = ? AND n.status = 'Fired' AND n.read_at IS NULL"
                ) + " ORDER BY n.fired_at, n.id",
                (owner_id,),
            ).fetchall()
        return [self._to_reminder(row) for row in rows]

    def mark_read(self, owner_id: str, notification_id: str, read_at: datetime) -> bool:
        with self._database.connection() as connection:
            cursor = connection.execute(
                """UPDATE notifications SET read_at = ?
                   WHERE id = ? AND owner_id = ? AND status = 'Fired' AND read_at IS NULL""",
                (serialize_device_datetime(read_at), notification_id, owner_id),
            )
        return cursor.rowcount == 1

"""Read model for a locally scheduled event reminder."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class EventReminder:
    id: str
    owner_id: str
    event_id: str
    event_title: str
    event_datetime: datetime
    scheduled_for: datetime
    offset_minutes: int
    status: str
    fired_at: datetime | None = None
    read_at: datetime | None = None

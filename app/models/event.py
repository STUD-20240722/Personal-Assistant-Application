"""Event domain entity (Section 11, UC-10 and UC-11)."""

from dataclasses import dataclass
from datetime import datetime

from app.models.enums import NotificationOffset
from app.models.schedule_item import ScheduleItem


@dataclass(slots=True)
class Event(ScheduleItem):
    event_datetime: datetime
    location: str | None = None
    description: str | None = None
    notification_offset: NotificationOffset = NotificationOffset.NONE

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise ValueError("Title is required.")
        if self.event_datetime.tzinfo is None or self.event_datetime.utcoffset() is None:
            raise ValueError("Event date and time must use the device time zone.")
        if not isinstance(self.notification_offset, NotificationOffset):
            self.notification_offset = NotificationOffset(self.notification_offset)

    def start_datetime(self) -> datetime:
        return self.event_datetime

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

    def start_datetime(self) -> datetime:
        return self.event_datetime

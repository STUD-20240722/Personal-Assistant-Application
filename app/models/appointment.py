from dataclasses import dataclass
from datetime import datetime

from app.models.schedule_item import ScheduleItem


@dataclass(slots=True)
class Appointment(ScheduleItem):
    start_time: datetime
    end_time: datetime
    location: str | None = None
    notes: str | None = None

    def start_datetime(self) -> datetime:
        return self.start_time

    def validate(self) -> None:
        if not self.title.strip():
            raise ValueError("Title is required.")
        if not isinstance(self.start_time, datetime) or not isinstance(self.end_time, datetime):
            raise ValueError("Start and end date-times are required.")
        if self.start_time.tzinfo is None or self.start_time.utcoffset() is None or self.end_time.tzinfo is None or self.end_time.utcoffset() is None:
            raise ValueError("Appointment date-times must use the device time zone.")
        if self.end_time <= self.start_time:
            raise ValueError("End time must be after start time")

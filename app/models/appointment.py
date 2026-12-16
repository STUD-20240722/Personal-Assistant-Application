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
        if self.end_time <= self.start_time:
            raise ValueError("End time must be after start time")

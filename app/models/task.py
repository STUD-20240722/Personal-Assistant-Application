from dataclasses import dataclass
from datetime import datetime

from app.models.enums import TaskPriority, TaskStatus
from app.models.schedule_item import ScheduleItem


@dataclass(slots=True)
class Task(ScheduleItem):
    due_date: datetime
    priority: TaskPriority = TaskPriority.MEDIUM
    status: TaskStatus = TaskStatus.NOT_STARTED

    def start_datetime(self) -> datetime:
        return self.due_date

    def validate(self) -> None:
        if not self.title.strip():
            raise ValueError("Title is required.")
        if not isinstance(self.due_date, datetime) or self.due_date.tzinfo is None or self.due_date.utcoffset() is None:
            raise ValueError("Task due date must use the device time zone.")
        if not isinstance(self.priority, TaskPriority):
            raise ValueError("Invalid task priority.")
        if not isinstance(self.status, TaskStatus):
            raise ValueError("Invalid task status.")

    def update_status(self, new_status: TaskStatus) -> None:
        if not isinstance(new_status, TaskStatus):
            raise ValueError("Invalid task status.")
        self.status = new_status

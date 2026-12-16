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

    def update_status(self, new_status: TaskStatus) -> None:
        if not isinstance(new_status, TaskStatus):
            raise ValueError("Invalid task status.")
        self.status = new_status

"""Local notification orchestration for the Time Scheduler (UC-11)."""

from datetime import datetime

from app.models.notification import EventReminder
from app.repositories.ports import NotificationRepositoryPort


class NotificationService:
    def __init__(self, repository: NotificationRepositoryPort):
        self._repository = repository

    def process_due_notifications(self, now: datetime | None = None) -> list[EventReminder]:
        current = now or datetime.now().astimezone()
        return self._repository.claim_due(current)

    def pending_for_owner(self, owner_id: str) -> list[EventReminder]:
        return self._repository.list_unread_for_owner(owner_id)

    def mark_read(self, owner_id: str, notification_id: str) -> bool:
        return self._repository.mark_read(owner_id, notification_id, datetime.now().astimezone())

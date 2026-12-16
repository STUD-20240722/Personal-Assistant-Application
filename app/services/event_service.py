"""Event CRUD and reminder configuration use cases (UC-10 and UC-11)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4

from app.domain_errors import NotFoundError, ValidationError
from app.models.enums import NotificationOffset
from app.models.event import Event
from app.repositories.ports import EventRepositoryPort


@dataclass(frozen=True, slots=True)
class EventSaveResult:
    event: Event
    past_event_warning: bool


class EventService:
    def __init__(self, repository: EventRepositoryPort):
        self._repository = repository

    @staticmethod
    def _build(
        owner_id: str, title: str, event_datetime: datetime,
        location: str | None, description: str | None,
        notification_offset: str | NotificationOffset, event_id: str | None = None,
    ) -> Event:
        clean_title = (title or "").strip()
        if not clean_title:
            raise ValidationError("Title is required.", "title")
        if len(clean_title) > 160:
            raise ValidationError("Title must be 160 characters or fewer.", "title")
        if event_datetime is None or event_datetime.tzinfo is None or event_datetime.utcoffset() is None:
            raise ValidationError("Enter a valid event date and time.", "event_datetime")
        try:
            offset = (
                notification_offset
                if isinstance(notification_offset, NotificationOffset)
                else NotificationOffset(notification_offset)
            )
        except (ValueError, TypeError) as exc:
            allowed = ", ".join(item.value for item in NotificationOffset)
            raise ValidationError(f"Choose one reminder option: {allowed}.", "notification_offset") from exc
        clean_location = (location or "").strip() or None
        clean_description = (description or "").strip() or None
        if clean_location and len(clean_location) > 200:
            raise ValidationError("Location must be 200 characters or fewer.", "location")
        if clean_description and len(clean_description) > 2000:
            raise ValidationError("Description must be 2000 characters or fewer.", "description")
        return Event(
            id=event_id or str(uuid4()), owner_id=owner_id, title=clean_title,
            event_datetime=event_datetime, location=clean_location,
            description=clean_description, notification_offset=offset,
        )

    def create(
        self, owner_id: str, title: str, event_datetime: datetime,
        location: str | None = None, description: str | None = None,
        notification_offset: str | NotificationOffset = NotificationOffset.NONE,
        now: datetime | None = None,
    ) -> EventSaveResult:
        event = self._build(
            owner_id, title, event_datetime, location, description, notification_offset
        )
        saved = self._repository.add(event)
        current = now or datetime.now().astimezone()
        return EventSaveResult(saved, saved.event_datetime <= current)

    def update(
        self, owner_id: str, event_id: str, title: str, event_datetime: datetime,
        location: str | None = None, description: str | None = None,
        notification_offset: str | NotificationOffset = NotificationOffset.NONE,
        now: datetime | None = None,
    ) -> EventSaveResult:
        if self._repository.find_by_id(owner_id, event_id) is None:
            raise NotFoundError("Event was not found.")
        event = self._build(
            owner_id, title, event_datetime, location, description,
            notification_offset, event_id=event_id,
        )
        saved = self._repository.update(event)
        current = now or datetime.now().astimezone()
        return EventSaveResult(saved, saved.event_datetime <= current)

    def get(self, owner_id: str, event_id: str) -> Event:
        event = self._repository.find_by_id(owner_id, event_id)
        if event is None:
            raise NotFoundError("Event was not found.")
        return event

    def list(self, owner_id: str) -> list[Event]:
        return self._repository.list_for_owner(owner_id)

    def delete(self, owner_id: str, event_id: str, confirmed: bool) -> None:
        if not confirmed:
            raise ValidationError("Please confirm event deletion.", "confirm_delete")
        self.get(owner_id, event_id)
        self._repository.delete(owner_id, event_id)

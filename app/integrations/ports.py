"""Stable ports for optional capabilities; the offline core does not depend on providers."""

from abc import ABC, abstractmethod
from datetime import date, datetime
from decimal import Decimal
from typing import Any


class DeviceNotificationPort(ABC):
    """Adapter contract for local/device notifications (FR-16, C-10)."""

    @abstractmethod
    def schedule(self, *, notification_id: str, title: str, scheduled_for: datetime) -> None: ...

    @abstractmethod
    def cancel(self, notification_id: str) -> None: ...


class BankAccountProviderPort(ABC):
    """Future optional online enhancement; never required by offline core (BR-15)."""

    @abstractmethod
    def is_available(self) -> bool: ...

    @abstractmethod
    def fetch_transactions(self, *, owner_id: str, start_date: date, end_date: date) -> list[dict[str, Any]]:
        """Return provider transactions in a future integration; no provider ships in V1."""
        ...


class OfflineBankAccountProvider(BankAccountProviderPort):
    """Default adapter: reports that optional bank connectivity is not enabled."""

    def is_available(self) -> bool:
        return False

    def fetch_transactions(self, *, owner_id: str, start_date: date, end_date: date) -> list[dict[str, Any]]:
        return []

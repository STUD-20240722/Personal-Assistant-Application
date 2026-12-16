"""Small local Time Scheduler; no network or third-party push service required."""

from __future__ import annotations

import logging
from threading import Event, Thread

from app.services.notification_service import NotificationService
from app.services.budget_service import BudgetService

logger = logging.getLogger(__name__)


class LocalTimeScheduler:
    """Poll due reminders while the local Flask process is running.

    Fired notifications are persisted. On the next page load, the web client
    retrieves unread fired notifications and presents them in-app. This is a
    local scheduler and intentionally has no external push dependency.
    """

    def __init__(
        self, notifications: NotificationService, budgets: BudgetService | None = None,
        interval_seconds: float = 2.0,
    ):
        self._notifications = notifications
        self._budgets = budgets
        self._interval = max(0.5, float(interval_seconds))
        self._stop = Event()
        self._thread: Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = Thread(target=self._run, name="personal-assistant-time-scheduler", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 2.0) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)

    def run_once(self) -> int:
        fired = len(self._notifications.process_due_notifications())
        if self._budgets is not None:
            fired += len(self._budgets.evaluate_all())
        return fired

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.run_once()
            except Exception:  # Keep scheduler alive if one tick encounters a transient DB issue.
                logger.exception("Local notification scheduler tick failed")
            self._stop.wait(self._interval)

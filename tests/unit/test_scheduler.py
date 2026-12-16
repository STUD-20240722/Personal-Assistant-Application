from app.infrastructure.scheduler import LocalTimeScheduler


class FakeNotifications:
    def __init__(self):
        self.calls = 0

    def process_due_notifications(self):
        self.calls += 1
        return [object()]


class FakeBudgetService:
    def __init__(self):
        self.calls = 0

    def evaluate_all(self):
        self.calls += 1
        return [object(), object()]


def test_time_scheduler_rechecks_event_reminders_and_budget_alerts():
    notifications = FakeNotifications()
    budgets = FakeBudgetService()
    scheduler = LocalTimeScheduler(notifications, budgets)
    assert scheduler.run_once() == 3
    assert notifications.calls == 1
    assert budgets.calls == 1

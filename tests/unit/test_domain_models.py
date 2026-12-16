from datetime import date, datetime, timezone
from decimal import Decimal

from app.models import Appointment, Event, Goal, ScheduleItem, Task, TaskPriority, TaskStatus


def test_schedule_item_subclasses_share_polymorphic_contract():
    start = datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc)
    appointment = Appointment("a1", "Meeting", "u1", start, datetime(2026, 12, 15, 11, 0, tzinfo=timezone.utc))
    task = Task("t1", "Submit work", "u1", start, TaskPriority.HIGH, TaskStatus.NOT_STARTED)
    event = Event("e1", "Birthday", "u1", start)

    for item in (appointment, task, event):
        assert isinstance(item, ScheduleItem)
        assert item.start_datetime() == start


def test_task_status_transition_accepts_only_specified_enum():
    task = Task("t1", "Task", "u1", datetime(2026, 12, 16, tzinfo=timezone.utc))
    task.update_status(TaskStatus.COMPLETED)
    assert task.status is TaskStatus.COMPLETED


def test_goal_numeric_progress_percentage_is_calculated():
    goal = Goal("g1", "u1", "Read 100 pages", target_value=Decimal("100"), current_progress=Decimal("50"))
    assert goal.calculate_percentage() == 50.0


def test_goal_date_only_progress_uses_start_and_target_dates():
    goal = Goal(
        "g2", "u1", "Practice", target_date=date(2026, 12, 25),
        start_date=date(2026, 12, 15),
    )
    assert goal.calculate_percentage(today=date(2026, 12, 20)) == 50.0

from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from app.domain_errors import ValidationError
from app.models.enums import GoalStatus, TaskPriority, TaskStatus


NOW = datetime(2026, 12, 15, 9, 0, tzinfo=timezone.utc)


def test_at22_dashboard_aggregates_all_four_sections(overview_dependencies):
    deps = overview_dependencies
    owner_id = deps["owner"].id

    appointment = deps["appointments"].create(
        owner_id, "Study group", datetime(2026, 12, 16, 10, tzinfo=timezone.utc),
        datetime(2026, 12, 16, 11, tzinfo=timezone.utc), location="Library",
    )
    assert appointment.saved
    deps["events"].create(
        owner_id, "Birthday", datetime(2026, 12, 16, 12, tzinfo=timezone.utc),
        location="Home",
    )
    task = deps["tasks"].create(
        owner_id, "Submit assignment", datetime(2026, 12, 16, 14, tzinfo=timezone.utc),
        priority=TaskPriority.HIGH, status=TaskStatus.NOT_STARTED,
    )
    assert task.saved
    goal = deps["goals"].create(owner_id, "Read 20 books", "20", None)
    deps["goals"].add_progress(owner_id, goal.id, "5")
    deps["budgets"].create(
        owner_id, date(2026, 12, 1), date(2026, 12, 31), "1000", None, 80
    )
    deps["expenses"].create(owner_id, "250", date(2026, 12, 15), "Food", now=NOW)

    snapshot = deps["dashboard"].snapshot(owner_id, now=NOW)

    assert [item.kind for item in snapshot.appointments_events] == ["Appointment", "Event"]
    assert snapshot.pending_tasks and snapshot.pending_tasks[0].title == "Submit assignment"
    assert snapshot.active_goals and snapshot.active_goals[0].percentage == 25.0
    assert snapshot.budget_statuses and snapshot.budget_statuses[0].total_expenses == Decimal("250")


def test_dashboard_excludes_past_commitments_and_completed_records(overview_dependencies):
    deps = overview_dependencies
    owner_id = deps["owner"].id
    past = datetime(2026, 12, 14, 10, tzinfo=timezone.utc)
    deps["appointments"].create(owner_id, "Old appointment", past,
                                 datetime(2026, 12, 14, 11, tzinfo=timezone.utc))
    deps["events"].create(owner_id, "Old event", past)
    task = deps["tasks"].create(
        owner_id, "Finished task", datetime(2026, 12, 14, 12, tzinfo=timezone.utc),
        status=TaskStatus.COMPLETED,
    )
    assert task.saved
    goal = deps["goals"].create(owner_id, "Finished goal", "1", None)
    deps["goals"].add_progress(owner_id, goal.id, "1")
    deps["goals"].resolve_completion(owner_id, goal.id, True)

    snapshot = deps["dashboard"].snapshot(owner_id, now=NOW)

    assert snapshot.appointments_events == ()
    assert snapshot.pending_tasks == ()
    assert snapshot.active_goals == ()


def test_at23_financial_summary_filters_to_selected_month(overview_dependencies):
    deps = overview_dependencies
    owner_id = deps["owner"].id
    deps["expenses"].create(owner_id, "300", date(2026, 11, 12), "Food", now=NOW)
    deps["expenses"].create(owner_id, "50", date(2026, 12, 2), "Food", now=NOW)
    deps["expenses"].create(owner_id, "25", date(2026, 12, 3), "Transport", now=NOW)

    summary = deps["summaries"].summarize(
        owner_id, start_date="2026-12-01", end_date="2026-12-31"
    )

    assert summary.total_expenses == Decimal("75")
    assert len(summary.expenses) == 2
    assert {item.expense_date.month for item in summary.expenses} == {12}
    assert dict(summary.expenses_by_category) == {
        "Food": Decimal("50"), "Transport": Decimal("25")
    }


def test_summary_applies_category_goal_status_priority_and_task_status_filters(overview_dependencies):
    deps = overview_dependencies
    owner_id = deps["owner"].id
    deps["expenses"].create(owner_id, "40", date(2026, 12, 2), "Food", now=NOW)
    deps["expenses"].create(owner_id, "60", date(2026, 12, 3), "Transport", now=NOW)
    active_goal = deps["goals"].create(owner_id, "Active goal", "10", None)
    deps["goals"].add_progress(owner_id, active_goal.id, "2")
    completed_goal = deps["goals"].create(owner_id, "Completed goal", "1", None)
    deps["goals"].add_progress(owner_id, completed_goal.id, "1")
    deps["goals"].resolve_completion(owner_id, completed_goal.id, True)
    high_task = deps["tasks"].create(
        owner_id, "High task", datetime(2026, 12, 10, 10, tzinfo=timezone.utc),
        priority=TaskPriority.HIGH, status=TaskStatus.IN_PROGRESS,
    )
    low_task = deps["tasks"].create(
        owner_id, "Low task", datetime(2026, 12, 11, 10, tzinfo=timezone.utc),
        priority=TaskPriority.LOW, status=TaskStatus.NOT_STARTED,
    )
    assert high_task.saved and low_task.saved

    summary = deps["summaries"].summarize(
        owner_id, category="Food", status=GoalStatus.ACTIVE.value,
        priority=TaskPriority.HIGH.value, task_status=TaskStatus.IN_PROGRESS.value,
    )

    assert summary.total_expenses == Decimal("40")
    assert [row.goal.id for row in summary.goal_rows] == [active_goal.id]
    assert [task.title for task in summary.tasks] == ["High task"]


def test_summary_empty_state_for_owner_without_matching_data(overview_dependencies):
    deps = overview_dependencies
    snapshot = deps["summaries"].summarize(deps["other"].id)
    assert snapshot.has_results is False
    assert snapshot.expenses == ()
    assert snapshot.goal_rows == ()
    assert snapshot.tasks == ()


@pytest.mark.parametrize(
    "filters,field",
    [
        ({"start_date": "not-a-date"}, "start_date"),
        ({"start_date": "2026-12-20", "end_date": "2026-12-01"}, "end_date"),
        ({"status": "Unknown"}, "status"),
        ({"priority": "Urgent"}, "priority"),
        ({"task_status": "Blocked"}, "task_status"),
    ],
)
def test_summary_rejects_invalid_filter_inputs(overview_dependencies, filters, field):
    with pytest.raises(ValidationError) as caught:
        overview_dependencies["summaries"].summarize(
            overview_dependencies["owner"].id, **filters
        )
    assert caught.value.field == field


def test_dashboard_and_summaries_do_not_expose_another_users_records(overview_dependencies):
    deps = overview_dependencies
    owner_id = deps["owner"].id
    other_id = deps["other"].id
    deps["expenses"].create(owner_id, "99", date(2026, 12, 15), "Private", now=NOW)
    goal = deps["goals"].create(owner_id, "Private goal", "10", None)
    deps["goals"].add_progress(owner_id, goal.id, "3")
    appointment_start = datetime(2026, 12, 16, 10, tzinfo=timezone.utc)
    deps["appointments"].create(
        owner_id, "Private appointment", appointment_start,
        datetime(2026, 12, 16, 11, tzinfo=timezone.utc),
    )

    other_dashboard = deps["dashboard"].snapshot(other_id, now=NOW)
    other_summary = deps["summaries"].summarize(other_id)

    assert other_dashboard.appointments_events == ()
    assert other_dashboard.active_goals == ()
    assert other_summary.total_expenses == Decimal("0")
    assert other_summary.goal_rows == ()
    assert other_summary.has_results is False


def test_summary_no_results_flag_respects_selected_period(overview_dependencies):
    deps = overview_dependencies
    owner_id = deps["owner"].id
    deps["expenses"].create(owner_id, "40", date(2026, 12, 2), "Food", now=NOW)

    summary = deps["summaries"].summarize(
        owner_id, start_date="2026-11-01", end_date="2026-11-30"
    )

    assert summary.expenses == ()
    assert summary.total_expenses == Decimal("0")
    assert summary.has_results is False

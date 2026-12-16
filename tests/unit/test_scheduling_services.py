from datetime import datetime, timezone, timedelta

import pytest

from app.domain_errors import NotFoundError, ValidationError
from app.models.enums import TaskPriority, TaskStatus


DEVICE_TZ = timezone(timedelta(hours=2))


def dt(day: int, hour: int, minute: int = 0):
    return datetime(2026, 12, day, hour, minute, tzinfo=DEVICE_TZ)


def create_user(auth, email):
    return auth.register(email, "Student123", email.split("@")[0])


def test_at05_user_cannot_read_update_or_delete_another_users_records(scheduling_dependencies):
    deps = scheduling_dependencies
    user_a = create_user(deps["auth"], "usera@example.com")
    user_b = create_user(deps["auth"], "userb@example.com")

    appointment = deps["appointments"].create(
        user_b.id, "Private appointment", dt(16, 10), dt(16, 11)
    ).record
    task = deps["tasks"].create(
        user_b.id, "Private task", dt(16, 12), "High", "Not Started"
    ).record

    assert deps["appointments"].list(user_a.id) == []
    assert deps["tasks"].list(user_a.id) == []
    assert deps["appointment_repository"].find_by_id(user_a.id, appointment.id) is None
    assert deps["task_repository"].find_by_id(user_a.id, task.id) is None

    with pytest.raises(NotFoundError):
        deps["appointments"].update(
            user_a.id, appointment.id, "Hijack", dt(16, 13), dt(16, 14)
        )
    with pytest.raises(NotFoundError):
        deps["tasks"].update_status(user_a.id, task.id, "Completed")
    with pytest.raises(NotFoundError):
        deps["appointments"].delete(user_a.id, appointment.id, confirmed=True)
    with pytest.raises(NotFoundError):
        deps["tasks"].delete(user_a.id, task.id, confirmed=True)

    assert deps["appointments"].get(user_b.id, appointment.id).title == "Private appointment"
    assert deps["tasks"].get(user_b.id, task.id).title == "Private task"


def test_at06_appointment_rejects_end_time_not_after_start(scheduling_dependencies):
    deps = scheduling_dependencies
    user = create_user(deps["auth"], "appt-validation@example.com")

    with pytest.raises(ValidationError, match="End time must be after start time") as error:
        deps["appointments"].create(user.id, "Invalid", dt(16, 11), dt(16, 10))

    assert error.value.field == "end_time"
    assert deps["appointments"].list(user.id) == []


def test_at07_appointments_are_chronological_and_date_range_filtered(scheduling_dependencies):
    deps = scheduling_dependencies
    user = create_user(deps["auth"], "appt-filter@example.com")
    deps["appointments"].create(user.id, "Later", dt(18, 10), dt(18, 11))
    deps["appointments"].create(user.id, "Within range", dt(17, 10), dt(17, 11))
    deps["appointments"].create(user.id, "Earlier", dt(15, 10), dt(15, 11))

    selected = deps["appointments"].list(user.id, "2026-12-16", "2026-12-17")

    assert [item.title for item in selected] == ["Within range"]
    assert [item.title for item in deps["appointments"].list(user.id)] == [
        "Earlier", "Within range", "Later"
    ]


def test_at08_appointment_delete_requires_confirmation_and_is_permanent(scheduling_dependencies):
    deps = scheduling_dependencies
    user = create_user(deps["auth"], "appt-delete@example.com")
    appointment = deps["appointments"].create(
        user.id, "Delete me", dt(16, 10), dt(16, 11)
    ).record

    with pytest.raises(ValidationError, match="confirm appointment deletion"):
        deps["appointments"].delete(user.id, appointment.id, confirmed=False)

    deps["appointments"].delete(user.id, appointment.id, confirmed=True)
    assert deps["appointments"].list(user.id) == []


def test_at09_task_creation_uses_exact_priority_and_status_enums(scheduling_dependencies):
    deps = scheduling_dependencies
    user = create_user(deps["auth"], "task-create@example.com")

    result = deps["tasks"].create(user.id, "Submit assignment", dt(16, 23, 59), "High", "Not Started")

    assert result.saved
    assert result.record.priority is TaskPriority.HIGH
    assert result.record.status is TaskStatus.NOT_STARTED

    with pytest.raises(ValidationError, match="Priority must be Low, Medium, or High"):
        deps["tasks"].create(user.id, "Bad priority", dt(17, 10), "Urgent", "Not Started")


def test_at10_task_status_can_be_marked_completed_and_reopened(scheduling_dependencies):
    deps = scheduling_dependencies
    user = create_user(deps["auth"], "task-status@example.com")
    task = deps["tasks"].create(user.id, "Finish report", dt(16, 17)).record

    completed = deps["tasks"].update_status(user.id, task.id, "Completed")
    assert completed.status is TaskStatus.COMPLETED
    reopened = deps["tasks"].update_status(user.id, task.id, "In Progress")
    assert reopened.status is TaskStatus.IN_PROGRESS


def test_at11_task_list_filters_by_priority_status_and_due_date(scheduling_dependencies):
    deps = scheduling_dependencies
    user = create_user(deps["auth"], "task-filter@example.com")
    deps["tasks"].create(user.id, "High today", dt(16, 17), "High", "Not Started")
    deps["tasks"].create(user.id, "Low today", dt(16, 18), "Low", "Not Started")
    deps["tasks"].create(user.id, "High tomorrow", dt(17, 18), "High", "Completed")

    high = deps["tasks"].list(user.id, priority="High")
    high_today = deps["tasks"].list(
        user.id, status="Not Started", priority="High",
        due_from="2026-12-16", due_to="2026-12-16",
    )

    assert [item.title for item in high] == ["High today", "High tomorrow"]
    assert [item.title for item in high_today] == ["High today"]


def test_at12_task_deadline_inside_appointment_warns_and_requires_override(scheduling_dependencies):
    deps = scheduling_dependencies
    user = create_user(deps["auth"], "conflict@example.com")
    deps["appointments"].create(user.id, "Study group", dt(16, 10), dt(16, 11))

    decision = deps["tasks"].create(
        user.id, "Submit assignment", dt(16, 10, 30), "High", "Not Started"
    )

    assert not decision.saved
    assert len(decision.conflicts) == 1
    assert decision.conflicts[0].kind == "Task deadline inside appointment"
    assert deps["tasks"].list(user.id) == []

    overridden = deps["tasks"].create(
        user.id, "Submit assignment", dt(16, 10, 30), "High", "Not Started",
        confirm_conflict=True,
    )
    assert overridden.saved
    assert overridden.record.title == "Submit assignment"


def test_appointment_overlap_warns_but_adjacent_appointments_do_not(scheduling_dependencies):
    deps = scheduling_dependencies
    user = create_user(deps["auth"], "overlap@example.com")
    deps["appointments"].create(user.id, "First", dt(16, 10), dt(16, 11))

    adjacent = deps["appointments"].create(user.id, "Adjacent", dt(16, 11), dt(16, 12))
    overlapping = deps["appointments"].create(user.id, "Overlap", dt(16, 10, 30), dt(16, 11, 30))

    assert adjacent.saved
    assert not overlapping.saved
    assert overlapping.conflicts[0].kind == "Overlapping appointment"


def test_edit_excludes_the_record_being_edited_from_conflicts(scheduling_dependencies):
    deps = scheduling_dependencies
    user = create_user(deps["auth"], "edit-own@example.com")
    appointment = deps["appointments"].create(
        user.id, "Original", dt(16, 10), dt(16, 11)
    ).record

    result = deps["appointments"].update(
        user.id, appointment.id, "Updated", dt(16, 10), dt(16, 11)
    )

    assert result.saved
    assert result.record.title == "Updated"


def test_task_delete_requires_confirmation(scheduling_dependencies):
    deps = scheduling_dependencies
    user = create_user(deps["auth"], "task-delete@example.com")
    task = deps["tasks"].create(user.id, "Delete task", dt(16, 17)).record

    with pytest.raises(ValidationError, match="confirm task deletion"):
        deps["tasks"].delete(user.id, task.id, confirmed=False)

    deps["tasks"].delete(user.id, task.id, confirmed=True)
    assert deps["tasks"].list(user.id) == []


def test_new_appointment_warns_when_existing_task_deadline_is_inside_it(scheduling_dependencies):
    deps = scheduling_dependencies
    user = create_user(deps["auth"], "appointment-task-conflict@example.com")
    deps["tasks"].create(user.id, "Assignment deadline", dt(16, 10, 30), "High", "Not Started")

    decision = deps["appointments"].create(
        user.id, "Study session", dt(16, 10), dt(16, 11)
    )

    assert not decision.saved
    assert decision.conflicts[0].kind == "Task deadline inside appointment"


def test_browser_local_datetime_is_saved_with_device_offset():
    from app.infrastructure.time_utils import parse_browser_local_datetime

    result = parse_browser_local_datetime("2026-12-16T10:30", "-120")

    assert result.isoformat() == "2026-12-16T10:30:00+02:00"

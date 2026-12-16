from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.domain_errors import NotFoundError, ValidationError
from app.models.enums import GoalStatus


def test_create_goal_with_numeric_target(goal_dependencies):
    service = goal_dependencies["service"]
    owner = goal_dependencies["owner"]

    goal = service.create(owner.id, "Read books", "100", None, "Read every day")

    assert goal.title == "Read books"
    assert goal.target_value == Decimal("100")
    assert goal.current_progress == Decimal("0")
    assert goal.status is GoalStatus.ACTIVE


def test_goal_requires_numeric_target_or_target_date(goal_dependencies):
    with pytest.raises(ValidationError, match="target value, a target date"):
        goal_dependencies["service"].create(
            goal_dependencies["owner"].id, "Incomplete goal", None, None
        )


@pytest.mark.parametrize("bad_target", ["0", "-1", "not-a-number", "NaN", "Infinity"])
def test_goal_rejects_invalid_target_values(goal_dependencies, bad_target):
    with pytest.raises(ValidationError):
        goal_dependencies["service"].create(
            goal_dependencies["owner"].id, "Bad target", bad_target, None
        )


def test_progress_update_accumulates_history_and_calculates_percentage(goal_dependencies):
    service = goal_dependencies["service"]
    owner = goal_dependencies["owner"]
    goal = service.create(owner.id, "Read 100 pages", "100", None)

    decision = service.add_progress(owner.id, goal.id, "50")

    assert decision.goal.current_progress == Decimal("50")
    assert decision.percentage == 50.0
    assert not decision.completion_confirmation_required
    history = service.progress_history(owner.id, goal.id)
    assert len(history) == 1
    assert history[0].amount == Decimal("50")


def test_reaching_100_percent_requires_completion_confirmation(goal_dependencies):
    service = goal_dependencies["service"]
    owner = goal_dependencies["owner"]
    goal = service.create(owner.id, "Finish course", "100", None)

    decision = service.add_progress(owner.id, goal.id, "100")

    assert decision.percentage == 100.0
    assert decision.completion_confirmation_required
    assert decision.goal.status is GoalStatus.PENDING_COMPLETION

    completed = service.resolve_completion(owner.id, goal.id, confirmed=True)
    assert completed.status is GoalStatus.COMPLETED


def test_user_can_decline_completion_and_continue_goal(goal_dependencies):
    service = goal_dependencies["service"]
    owner = goal_dependencies["owner"]
    goal = service.create(owner.id, "Practice", "10", None)
    service.add_progress(owner.id, goal.id, "10")

    active = service.resolve_completion(owner.id, goal.id, confirmed=False)
    assert active.status is GoalStatus.ACTIVE

    # User can increase the target, then continue recording progress.
    updated = service.update(owner.id, goal.id, "Practice more", "20", None)
    assert updated.status is GoalStatus.ACTIVE
    assert updated.current_progress == Decimal("10")
    next_update = service.add_progress(owner.id, goal.id, "5")
    assert next_update.percentage == 75.0


def test_progress_rejects_negative_non_numeric_and_over_target_values(goal_dependencies):
    service = goal_dependencies["service"]
    owner = goal_dependencies["owner"]
    goal = service.create(owner.id, "Read", "100", None)

    for invalid in ("-1", "abc", "NaN", "Infinity"):
        with pytest.raises(ValidationError):
            service.add_progress(owner.id, goal.id, invalid)

    service.add_progress(owner.id, goal.id, "75")
    with pytest.raises(ValidationError, match="cannot exceed the target"):
        service.add_progress(owner.id, goal.id, "26")

    assert service.get(owner.id, goal.id).current_progress == Decimal("75")
    assert len(service.progress_history(owner.id, goal.id)) == 1


def test_date_only_goal_uses_elapsed_time_and_prompts_once(goal_dependencies):
    service = goal_dependencies["service"]
    owner = goal_dependencies["owner"]
    start = date.today() - timedelta(days=10)
    target = date.today() - timedelta(days=1)
    goal = service.create(owner.id, "Prepare for exam", None, target, start_date=start)

    listed = service.list(owner.id)
    assert listed[0].id == goal.id
    assert listed[0].calculate_percentage() == 100.0
    assert listed[0].status is GoalStatus.PENDING_COMPLETION

    declined = service.resolve_completion(owner.id, goal.id, confirmed=False)
    assert declined.status is GoalStatus.ACTIVE
    assert declined.completion_prompt_dismissed
    assert service.list(owner.id)[0].status is GoalStatus.ACTIVE


def test_goal_update_keeps_recorded_progress_and_rejects_lower_target(goal_dependencies):
    service = goal_dependencies["service"]
    owner = goal_dependencies["owner"]
    goal = service.create(owner.id, "Study", "100", None)
    service.add_progress(owner.id, goal.id, "50")

    updated = service.update(owner.id, goal.id, "Study harder", "120", None, "Updated description")
    assert updated.current_progress == Decimal("50")
    assert updated.target_value == Decimal("120")

    with pytest.raises(ValidationError, match="cannot be lower"):
        service.update(owner.id, goal.id, "Study", "40", None)


def test_goal_owner_cannot_read_or_delete_another_users_goal(goal_dependencies):
    service = goal_dependencies["service"]
    owner = goal_dependencies["owner"]
    other = goal_dependencies["other"]
    goal = service.create(owner.id, "Private goal", "100", None)

    with pytest.raises(NotFoundError):
        service.get(other.id, goal.id)
    with pytest.raises(NotFoundError):
        service.update(other.id, goal.id, "Stolen", "200", None)
    with pytest.raises(NotFoundError):
        service.add_progress(other.id, goal.id, "10")
    with pytest.raises(NotFoundError):
        service.progress_history(other.id, goal.id)
    with pytest.raises(NotFoundError):
        service.delete(other.id, goal.id, confirmed=True)
    assert service.get(owner.id, goal.id).title == "Private goal"


def test_delete_goal_cascades_to_all_progress_history(goal_dependencies):
    service = goal_dependencies["service"]
    owner = goal_dependencies["owner"]
    goal = service.create(owner.id, "Goal with history", "100", None)
    service.add_progress(owner.id, goal.id, "10")
    service.add_progress(owner.id, goal.id, "15")
    assert len(service.progress_history(owner.id, goal.id)) == 2

    with pytest.raises(ValidationError, match="confirm goal deletion"):
        service.delete(owner.id, goal.id, confirmed=False)
    service.delete(owner.id, goal.id, confirmed=True)

    assert service.list(owner.id) == []
    with goal_dependencies["database"].connection() as connection:
        remaining = connection.execute(
            "SELECT COUNT(*) AS count FROM goal_progress WHERE goal_id = ?", (goal.id,)
        ).fetchone()["count"]
    assert remaining == 0

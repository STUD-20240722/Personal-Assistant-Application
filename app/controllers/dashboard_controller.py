"""Read-only dashboard controller with live goal progress (UC-17)."""

from flask import Blueprint, g, render_template

from app.controllers.decorators import login_required
from app.models.enums import GoalStatus
from app.services.goal_service import GoalService


class DashboardController:
    def __init__(self, goals: GoalService | None = None):
        self.goals = goals
        self.blueprint = Blueprint("dashboard", __name__)
        self.blueprint.add_url_rule("/", view_func=self.index, methods=["GET"])
        self.blueprint.add_url_rule("/dashboard", view_func=self.index, methods=["GET"])

    @login_required
    def index(self):
        active_goals = []
        if self.goals is not None:
            active_goals = [
                {"goal": goal, "percentage": round(goal.calculate_percentage(), 1)}
                for goal in self.goals.list(g.current_user.id)
                if goal.status is not GoalStatus.COMPLETED
            ][:5]
        sections = {
            "appointments_events": [],
            "pending_tasks": [],
            "active_goals": active_goals,
            "budget_status": None,
        }
        return render_template("dashboard.html", user=g.current_user, sections=sections)

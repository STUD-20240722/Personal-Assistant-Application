"""Read-only MVC controller for UC-17's consolidated dashboard."""

from flask import Blueprint, g, render_template, url_for

from app.controllers.decorators import login_required
from app.services.dashboard_service import DashboardService


class DashboardController:
    def __init__(self, dashboard: DashboardService):
        self.dashboard = dashboard
        self.blueprint = Blueprint("dashboard", __name__)
        self.blueprint.add_url_rule("/", view_func=self.index, methods=["GET"])
        self.blueprint.add_url_rule("/dashboard", view_func=self.index, methods=["GET"])

    @login_required
    def index(self):
        snapshot = self.dashboard.snapshot(g.current_user.id)
        return render_template(
            "dashboard.html", user=g.current_user, sections=snapshot,
            appointment_url=url_for("scheduling.appointments_page"),
            task_url=url_for("scheduling.tasks_page"),
            goal_url=url_for("goals.goals_page"),
            event_url=url_for("events.events_page"),
            finance_url=url_for("finance.finance_page"),
        )

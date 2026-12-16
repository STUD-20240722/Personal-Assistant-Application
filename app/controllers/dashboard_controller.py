"""Dashboard controller. The four read-only sections are introduced in Stage 1."""

from flask import Blueprint, g, render_template

from app.controllers.decorators import login_required


class DashboardController:
    def __init__(self):
        self.blueprint = Blueprint("dashboard", __name__)
        self.blueprint.add_url_rule("/", view_func=self.index, methods=["GET"])
        self.blueprint.add_url_rule("/dashboard", view_func=self.index, methods=["GET"])

    @login_required
    def index(self):
        # Later stages inject aggregated data from DashboardService.
        empty_sections = {
            "appointments_events": [],
            "pending_tasks": [],
            "active_goals": [],
            "budget_status": None,
        }
        return render_template("dashboard.html", user=g.current_user, sections=empty_sections)

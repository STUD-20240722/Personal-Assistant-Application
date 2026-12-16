"""MVC controller for UC-18: view and filter goal / finance summaries."""

from flask import Blueprint, g, render_template, request

from app.controllers.decorators import login_required
from app.domain_errors import DomainError
from app.models.enums import GoalStatus, TaskPriority, TaskStatus
from app.services.summary_service import SummaryService


class SummaryController:
    def __init__(self, summaries: SummaryService):
        self.summaries = summaries
        self.blueprint = Blueprint("summaries", __name__)
        self.blueprint.add_url_rule("/summaries", view_func=self.index, methods=["GET"])

    @login_required
    def index(self):
        filters = {
            "start_date": request.args.get("start_date", ""),
            "end_date": request.args.get("end_date", ""),
            "category": request.args.get("category", ""),
            "status": request.args.get("status", ""),
            "priority": request.args.get("priority", ""),
            "task_status": request.args.get("task_status", ""),
            "goal_id": request.args.get("goal_id", ""),
        }
        errors = {}
        try:
            snapshot = self.summaries.summarize(g.current_user.id, **filters)
        except DomainError as exc:
            errors[exc.field or "_form"] = str(exc)
            # Keep the user's original filter values visible, while using an
            # unfiltered safe snapshot to avoid replacing the page with an error.
            snapshot = self.summaries.summarize(g.current_user.id)
        return render_template(
            "summaries.html", user=g.current_user, summary=snapshot,
            filters=filters, errors=errors,
            goal_statuses=list(GoalStatus), priorities=list(TaskPriority),
            task_statuses=list(TaskStatus),
        )

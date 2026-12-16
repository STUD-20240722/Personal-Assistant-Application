"""MVC controller for UC-08 (Manage Goals) and UC-09 (Track Goal Progress)."""

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.controllers.decorators import login_required
from app.domain_errors import DomainError
from app.services.goal_service import GoalService


class GoalController:
    def __init__(self, goals: GoalService):
        self.goals = goals
        self.blueprint = Blueprint("goals", __name__)
        self._register_routes()

    def _register_routes(self) -> None:
        routes = [
            ("/goals", self.goals_page, ["GET", "POST"], "goals_page"),
            ("/goals/<goal_id>/edit", self.edit_goal, ["GET", "POST"], "edit_goal"),
            ("/goals/<goal_id>/delete", self.delete_goal, ["POST"], "delete_goal"),
            ("/goals/<goal_id>/progress", self.add_progress, ["POST"], "add_progress"),
            ("/goals/<goal_id>/completion", self.resolve_completion, ["POST"], "resolve_completion"),
        ]
        for rule, view, methods, endpoint in routes:
            self.blueprint.add_url_rule(rule, view_func=view, methods=methods, endpoint=endpoint)

    @login_required
    def goals_page(self):
        if request.method == "POST":
            form_data = request.form.to_dict()
            errors = {}
            try:
                self.goals.create(
                    owner_id=g.current_user.id,
                    title=form_data.get("title", ""),
                    target_value=form_data.get("target_value"),
                    target_date=form_data.get("target_date"),
                    description=form_data.get("description"),
                )
                flash("Goal created.", "success")
                return redirect(url_for("goals.goals_page"))
            except DomainError as exc:
                errors[exc.field or "_form"] = str(exc)
            return self._render_goals(form_data=form_data, errors=errors)
        return self._render_goals()

    @login_required
    def edit_goal(self, goal_id: str):
        if request.method == "GET":
            try:
                goal = self.goals.get(g.current_user.id, goal_id)
            except DomainError as exc:
                flash(str(exc), "error")
                return redirect(url_for("goals.goals_page"))
            return self._render_goals(
                edit_id=goal_id,
                form_data={
                    "title": goal.title,
                    "target_value": str(goal.target_value) if goal.target_value is not None else "",
                    "target_date": goal.target_date.isoformat() if goal.target_date else "",
                    "description": goal.description or "",
                },
            )

        form_data = request.form.to_dict()
        errors = {}
        try:
            self.goals.update(
                owner_id=g.current_user.id,
                goal_id=goal_id,
                title=form_data.get("title", ""),
                target_value=form_data.get("target_value"),
                target_date=form_data.get("target_date"),
                description=form_data.get("description"),
            )
            flash("Goal updated.", "success")
            return redirect(url_for("goals.goals_page"))
        except DomainError as exc:
            errors[exc.field or "_form"] = str(exc)
        return self._render_goals(edit_id=goal_id, form_data=form_data, errors=errors)

    @login_required
    def delete_goal(self, goal_id: str):
        try:
            self.goals.delete(
                owner_id=g.current_user.id,
                goal_id=goal_id,
                confirmed=request.form.get("confirmed") == "yes",
            )
            flash("Goal and its progress history permanently deleted.", "success")
        except DomainError as exc:
            flash(str(exc), "error")
        return redirect(url_for("goals.goals_page"))

    @login_required
    def add_progress(self, goal_id: str):
        amount = request.form.get("amount", "")
        try:
            decision = self.goals.add_progress(g.current_user.id, goal_id, amount)
            if decision.completion_confirmation_required:
                flash("Your goal has reached 100%. Confirm whether it is complete.", "warning")
            else:
                flash(f"Progress updated to {decision.percentage:g}%.", "success")
            return redirect(url_for("goals.goals_page"))
        except DomainError as exc:
            return self._render_goals(
                progress_errors={goal_id: str(exc)},
                progress_values={goal_id: amount},
            )

    @login_required
    def resolve_completion(self, goal_id: str):
        confirmed = request.form.get("decision") == "confirm"
        try:
            self.goals.resolve_completion(g.current_user.id, goal_id, confirmed)
            flash(
                "Goal marked as completed." if confirmed else "Goal remains active. You can continue working on it.",
                "success",
            )
        except DomainError as exc:
            flash(str(exc), "error")
        return redirect(url_for("goals.goals_page"))

    def _render_goals(
        self, form_data=None, errors=None, edit_id=None,
        progress_errors=None, progress_values=None,
    ):
        goals = self.goals.list(g.current_user.id)
        goal_cards = []
        for goal in goals:
            goal_cards.append({
                "goal": goal,
                "percentage": round(goal.calculate_percentage(), 1),
                "history": self.goals.progress_history(g.current_user.id, goal.id),
            })
        return render_template(
            "goals.html",
            user=g.current_user,
            goal_cards=goal_cards,
            form_data=form_data or {},
            errors=errors or {},
            edit_id=edit_id,
            progress_errors=progress_errors or {},
            progress_values=progress_values or {},
        )

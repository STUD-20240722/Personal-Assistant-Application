"""MVC controller for UC-01 through UC-04."""

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

from app.domain_errors import (
    AuthenticationError, DuplicateEmailError, DomainError, ValidationError,
)
from app.controllers.decorators import login_required
from app.services.auth_service import AuthService


class AuthController:
    def __init__(self, auth_service: AuthService):
        self.auth_service = auth_service
        self.blueprint = Blueprint("auth", __name__)
        self._register_routes()

    def _register_routes(self) -> None:
        self.blueprint.add_url_rule("/register", view_func=self.register, methods=["GET", "POST"])
        self.blueprint.add_url_rule("/login", view_func=self.login, methods=["GET", "POST"])
        self.blueprint.add_url_rule("/logout", view_func=self.logout, methods=["POST"])
        self.blueprint.add_url_rule("/profile", view_func=self.profile, methods=["GET", "POST"])
        self.blueprint.add_url_rule("/profile/password", view_func=self.change_password, methods=["POST"])

    def register(self):
        if g.current_user is not None:
            return redirect(url_for("dashboard.index"))
        if request.method == "POST":
            form_data = request.form.to_dict()
            try:
                user = self.auth_service.register(
                    email=form_data.get("email", ""),
                    password=form_data.get("password", ""),
                    confirm_password=form_data.get("confirm_password", ""),
                    display_name=form_data.get("display_name", ""),
                )
                session.clear()
                session["user_id"] = user.id
                flash("Your account has been created.", "success")
                return redirect(url_for("dashboard.index"))
            except (ValidationError, DuplicateEmailError) as exc:
                flash(str(exc), "error")
                return render_template("register.html", form_data=form_data)
        return render_template("register.html", form_data={})

    def login(self):
        if g.current_user is not None:
            return redirect(url_for("dashboard.index"))
        if request.method == "POST":
            try:
                user = self.auth_service.authenticate(
                    request.form.get("email", ""), request.form.get("password", "")
                )
                session.clear()
                session["user_id"] = user.id
                flash(f"Welcome back, {user.display_name}.", "success")
                return redirect(url_for("dashboard.index"))
            except AuthenticationError as exc:
                # The message is intentionally identical for unknown email and bad password.
                flash(str(exc), "error")
        return render_template("login.html", email=request.form.get("email", ""))

    @login_required
    def profile(self):
        if request.method == "POST":
            try:
                updated = self.auth_service.update_profile(
                    g.current_user.id, request.form.get("display_name", "")
                )
                g.current_user = updated
                flash("Profile updated.", "success")
            except DomainError as exc:
                flash(str(exc), "error")
        return render_template("profile.html", user=g.current_user)

    @login_required
    def change_password(self):
        try:
            self.auth_service.change_password(
                user_id=g.current_user.id,
                current_password=request.form.get("current_password", ""),
                new_password=request.form.get("new_password", ""),
                confirm_password=request.form.get("confirm_password", ""),
            )
            flash("Password changed successfully. You remain logged in.", "success")
        except DomainError as exc:
            flash(str(exc), "error")
        return redirect(url_for("auth.profile"))

    @staticmethod
    def logout():
        session.clear()
        flash("You have been logged out.", "success")
        return redirect(url_for("auth.login"))

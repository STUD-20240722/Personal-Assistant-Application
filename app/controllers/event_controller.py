"""MVC controller for UC-10 Manage Events and UC-11 Configure Reminders."""

from datetime import datetime

from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for

from app.controllers.decorators import login_required
from app.domain_errors import DomainError
from app.infrastructure.time_utils import datetime_local_value, parse_browser_local_datetime
from app.models.enums import NotificationOffset
from app.services.event_service import EventService
from app.services.notification_service import NotificationService


class EventController:
    def __init__(self, events: EventService, notifications: NotificationService):
        self.events = events
        self.notifications = notifications
        self.blueprint = Blueprint("events", __name__)
        self._register_routes()

    def _register_routes(self) -> None:
        routes = [
            ("/events", self.events_page, ["GET", "POST"], "events_page"),
            ("/events/<event_id>/edit", self.edit_event, ["GET", "POST"], "edit_event"),
            ("/events/<event_id>/delete", self.delete_event, ["POST"], "delete_event"),
            ("/api/notifications/pending", self.pending_notifications, ["GET"], "pending_notifications"),
            ("/api/notifications/<notification_id>/read", self.mark_notification_read, ["POST"], "mark_notification_read"),
        ]
        for rule, view, methods, endpoint in routes:
            self.blueprint.add_url_rule(rule, view_func=view, methods=methods, endpoint=endpoint)

    @login_required
    def events_page(self):
        if request.method == "POST":
            form_data = request.form.to_dict()
            errors = {}
            try:
                result = self.events.create(
                    owner_id=g.current_user.id,
                    title=form_data.get("title", ""),
                    event_datetime=self._form_datetime(),
                    location=form_data.get("location"),
                    description=form_data.get("description"),
                    notification_offset=form_data.get("notification_offset", NotificationOffset.NONE.value),
                )
                flash("Event created and reminder saved." if result.event.notification_offset is not NotificationOffset.NONE else "Event created.", "success")
                if result.past_event_warning:
                    flash("This event is in the past. It was saved, but a reminder may be delivered immediately if its scheduled time has passed.", "warning")
                return redirect(url_for("events.events_page"))
            except DomainError as exc:
                errors[exc.field or "_form"] = str(exc)
            except (TypeError, ValueError) as exc:
                errors["_form"] = str(exc)
            return self._render_events(form_data=form_data, errors=errors)
        return self._render_events()

    @login_required
    def edit_event(self, event_id: str):
        if request.method == "GET":
            try:
                event = self.events.get(g.current_user.id, event_id)
            except DomainError as exc:
                flash(str(exc), "error")
                return redirect(url_for("events.events_page"))
            return self._render_events(
                edit_id=event_id,
                form_data={
                    "title": event.title,
                    "event_datetime": datetime_local_value(event.event_datetime),
                    "location": event.location or "",
                    "description": event.description or "",
                    "notification_offset": event.notification_offset.value,
                },
            )

        form_data = request.form.to_dict()
        errors = {}
        try:
            result = self.events.update(
                owner_id=g.current_user.id,
                event_id=event_id,
                title=form_data.get("title", ""),
                event_datetime=self._form_datetime(),
                location=form_data.get("location"),
                description=form_data.get("description"),
                notification_offset=form_data.get("notification_offset", NotificationOffset.NONE.value),
            )
            flash("Event and its reminder were updated.", "success")
            if result.past_event_warning:
                flash("This event is in the past. It was saved, but a reminder may be delivered immediately if its scheduled time has passed.", "warning")
            return redirect(url_for("events.events_page"))
        except DomainError as exc:
            errors[exc.field or "_form"] = str(exc)
        except (TypeError, ValueError) as exc:
            errors["_form"] = str(exc)
        return self._render_events(event_id, form_data, errors)

    @login_required
    def delete_event(self, event_id: str):
        try:
            self.events.delete(
                g.current_user.id, event_id,
                confirmed=request.form.get("confirmed") == "yes",
            )
            flash("Event permanently deleted and its reminder cancelled.", "success")
        except DomainError as exc:
            flash(str(exc), "error")
        return redirect(url_for("events.events_page"))

    @login_required
    def pending_notifications(self):
        # Also catch up due reminders when the browser is reopened after downtime.
        self.notifications.process_due_notifications()
        notifications = self.notifications.pending_for_owner(g.current_user.id)
        return jsonify([
            {
                "id": item.id,
                "title": item.event_title,
                "event_datetime": item.event_datetime.isoformat(),
                "scheduled_for": item.scheduled_for.isoformat(),
            }
            for item in notifications
        ])

    @login_required
    def mark_notification_read(self, notification_id: str):
        changed = self.notifications.mark_read(g.current_user.id, notification_id)
        if not changed:
            return jsonify({"ok": False, "message": "Notification was not found."}), 404
        return jsonify({"ok": True})

    def _render_events(self, edit_id=None, form_data=None, errors=None):
        return render_template(
            "events.html",
            user=g.current_user,
            events=self.events.list(g.current_user.id),
            offsets=list(NotificationOffset),
            form_data=form_data or {},
            errors=errors or {},
            edit_id=edit_id,
        )

    @staticmethod
    def _form_datetime() -> datetime:
        value = request.form.get("event_datetime", "")
        if not value.strip():
            from app.domain_errors import ValidationError
            raise ValidationError("This field is required.", "event_datetime")
        try:
            return parse_browser_local_datetime(
                value, request.form.get("device_timezone_offset")
            )
        except ValueError as exc:
            from app.domain_errors import ValidationError
            raise ValidationError(str(exc), "event_datetime") from exc

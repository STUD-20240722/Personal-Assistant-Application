"""HTTP controllers for appointment and task use cases (UC-05, UC-06, UC-07)."""

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.controllers.decorators import login_required
from app.domain_errors import DomainError, ValidationError
from app.infrastructure.time_utils import datetime_local_value, parse_browser_local_datetime
from app.models.enums import TaskPriority, TaskStatus
from app.services.scheduling_service import AppointmentService, TaskService


class SchedulingController:
    def __init__(self, appointments: AppointmentService, tasks: TaskService):
        self.appointments = appointments
        self.tasks = tasks
        self.blueprint = Blueprint("scheduling", __name__)
        self._register_routes()

    def _register_routes(self) -> None:
        routes = [
            ("/appointments", self.appointments_page, ["GET", "POST"], "appointments_page"),
            ("/appointments/<appointment_id>/edit", self.edit_appointment, ["GET", "POST"], "edit_appointment"),
            ("/appointments/<appointment_id>/delete", self.delete_appointment, ["POST"], "delete_appointment"),
            ("/tasks", self.tasks_page, ["GET", "POST"], "tasks_page"),
            ("/tasks/<task_id>/edit", self.edit_task, ["GET", "POST"], "edit_task"),
            ("/tasks/<task_id>/status", self.update_task_status, ["POST"], "update_task_status"),
            ("/tasks/<task_id>/delete", self.delete_task, ["POST"], "delete_task"),
        ]
        for rule, view, methods, endpoint in routes:
            self.blueprint.add_url_rule(rule, view_func=view, methods=methods, endpoint=endpoint)

    @login_required
    def appointments_page(self):
        filters = {
            "start_date": request.args.get("start_date", ""),
            "end_date": request.args.get("end_date", ""),
        }
        form_data = request.form.to_dict() if request.method == "POST" else {}
        errors = {}
        conflicts = ()

        if request.method == "POST" and request.form.get("cancel_conflict") == "1":
            flash("Nothing was saved. Your form values are still available to edit.", "warning")
        elif request.method == "POST":
            try:
                decision = self.appointments.create(
                    owner_id=g.current_user.id,
                    title=request.form.get("title", ""),
                    start_time=self._form_datetime("start_time"),
                    end_time=self._form_datetime("end_time"),
                    location=request.form.get("location"),
                    notes=request.form.get("notes"),
                    confirm_conflict=request.form.get("confirm_conflict") == "1",
                )
                if not decision.saved:
                    conflicts = decision.conflicts
                    flash("A scheduling conflict was found. Review it before saving.", "warning")
                else:
                    flash("Appointment saved.", "success")
                    return redirect(url_for("scheduling.appointments_page"))
            except DomainError as exc:
                errors[exc.field or "_form"] = str(exc)
            except (TypeError, ValueError) as exc:
                errors["_form"] = str(exc)

        try:
            appointments = self.appointments.list(
                g.current_user.id, filters["start_date"], filters["end_date"]
            )
        except DomainError as exc:
            appointments = self.appointments.list(g.current_user.id)
            errors[exc.field or "_form"] = str(exc)

        view_mode = request.args.get("view", "list")
        calendar_groups = []
        if view_mode == "calendar":
            grouped = {}
            for item in appointments:
                grouped.setdefault(item.start_time.date(), []).append(item)
            calendar_groups = sorted(grouped.items(), key=lambda pair: pair[0])
        else:
            view_mode = "list"

        return render_template(
            "appointments.html", user=g.current_user, appointments=appointments,
            filters=filters, form_data=form_data, errors=errors, conflicts=conflicts,
            edit_id=None, datetime_local_value=datetime_local_value,
            view_mode=view_mode, calendar_groups=calendar_groups,
        )

    @login_required
    def edit_appointment(self, appointment_id: str):
        if request.method == "GET":
            try:
                item = self.appointments.get(g.current_user.id, appointment_id)
            except DomainError as exc:
                flash(str(exc), "error")
                return redirect(url_for("scheduling.appointments_page"))
            form_data = {
                "title": item.title,
                "start_time": datetime_local_value(item.start_time),
                "end_time": datetime_local_value(item.end_time),
                "location": item.location or "",
                "notes": item.notes or "",
            }
            return self._render_appointment_edit(appointment_id, form_data)

        form_data = request.form.to_dict()
        errors = {}
        conflicts = ()
        if request.form.get("cancel_conflict") == "1":
            flash("Nothing was saved. Your form values are still available to edit.", "warning")
        else:
            try:
                decision = self.appointments.update(
                    owner_id=g.current_user.id,
                    appointment_id=appointment_id,
                    title=request.form.get("title", ""),
                    start_time=self._form_datetime("start_time"),
                    end_time=self._form_datetime("end_time"),
                    location=request.form.get("location"),
                    notes=request.form.get("notes"),
                    confirm_conflict=request.form.get("confirm_conflict") == "1",
                )
                if not decision.saved:
                    conflicts = decision.conflicts
                    flash("A scheduling conflict was found. Review it before saving.", "warning")
                else:
                    flash("Appointment updated.", "success")
                    return redirect(url_for("scheduling.appointments_page"))
            except DomainError as exc:
                errors[exc.field or "_form"] = str(exc)
            except (TypeError, ValueError) as exc:
                errors["_form"] = str(exc)
        return self._render_appointment_edit(appointment_id, form_data, errors, conflicts)

    def _render_appointment_edit(self, appointment_id, form_data, errors=None, conflicts=()):
        try:
            appointments = self.appointments.list(g.current_user.id)
        except DomainError:
            appointments = []
        return render_template(
            "appointments.html", user=g.current_user, appointments=appointments,
            filters={"start_date": "", "end_date": ""}, form_data=form_data,
            errors=errors or {}, conflicts=conflicts, edit_id=appointment_id,
            datetime_local_value=datetime_local_value, view_mode="list", calendar_groups=[],
        )

    @login_required
    def delete_appointment(self, appointment_id: str):
        try:
            self.appointments.delete(
                g.current_user.id, appointment_id,
                confirmed=request.form.get("confirmed") == "yes",
            )
            flash("Appointment permanently deleted.", "success")
        except DomainError as exc:
            flash(str(exc), "error")
        return redirect(url_for("scheduling.appointments_page"))

    @login_required
    def tasks_page(self):
        filters = {
            "status": request.args.get("status", ""),
            "priority": request.args.get("priority", ""),
            "due_from": request.args.get("due_from", ""),
            "due_to": request.args.get("due_to", ""),
        }
        form_data = request.form.to_dict() if request.method == "POST" else {}
        errors = {}
        conflicts = ()

        if request.method == "POST" and request.form.get("cancel_conflict") == "1":
            flash("Nothing was saved. Your form values are still available to edit.", "warning")
        elif request.method == "POST":
            try:
                decision = self.tasks.create(
                    owner_id=g.current_user.id,
                    title=request.form.get("title", ""),
                    due_date=self._form_datetime("due_date"),
                    priority=request.form.get("priority", TaskPriority.MEDIUM.value),
                    status=request.form.get("status", TaskStatus.NOT_STARTED.value),
                    confirm_conflict=request.form.get("confirm_conflict") == "1",
                )
                if not decision.saved:
                    conflicts = decision.conflicts
                    flash("A scheduling conflict was found. Review it before saving.", "warning")
                else:
                    flash("Task saved.", "success")
                    return redirect(url_for("scheduling.tasks_page"))
            except DomainError as exc:
                errors[exc.field or "_form"] = str(exc)
            except (TypeError, ValueError) as exc:
                errors["_form"] = str(exc)

        try:
            tasks = self.tasks.list(
                g.current_user.id, filters["status"], filters["priority"],
                filters["due_from"], filters["due_to"],
            )
        except DomainError as exc:
            tasks = self.tasks.list(g.current_user.id)
            errors[exc.field or "_form"] = str(exc)

        return render_template(
            "tasks.html", user=g.current_user, tasks=tasks, filters=filters,
            form_data=form_data, errors=errors, conflicts=conflicts, edit_id=None,
            priorities=list(TaskPriority), statuses=list(TaskStatus),
            datetime_local_value=datetime_local_value,
        )

    @login_required
    def edit_task(self, task_id: str):
        if request.method == "GET":
            try:
                item = self.tasks.get(g.current_user.id, task_id)
            except DomainError as exc:
                flash(str(exc), "error")
                return redirect(url_for("scheduling.tasks_page"))
            form_data = {
                "title": item.title,
                "due_date": datetime_local_value(item.due_date),
                "priority": item.priority.value,
                "status": item.status.value,
            }
            return self._render_task_edit(task_id, form_data)

        form_data = request.form.to_dict()
        errors = {}
        conflicts = ()
        if request.form.get("cancel_conflict") == "1":
            flash("Nothing was saved. Your form values are still available to edit.", "warning")
        else:
            try:
                decision = self.tasks.update(
                    owner_id=g.current_user.id,
                    task_id=task_id,
                    title=request.form.get("title", ""),
                    due_date=self._form_datetime("due_date"),
                    priority=request.form.get("priority", ""),
                    status=request.form.get("status", ""),
                    confirm_conflict=request.form.get("confirm_conflict") == "1",
                )
                if not decision.saved:
                    conflicts = decision.conflicts
                    flash("A scheduling conflict was found. Review it before saving.", "warning")
                else:
                    flash("Task updated.", "success")
                    return redirect(url_for("scheduling.tasks_page"))
            except DomainError as exc:
                errors[exc.field or "_form"] = str(exc)
            except (TypeError, ValueError) as exc:
                errors["_form"] = str(exc)
        return self._render_task_edit(task_id, form_data, errors, conflicts)

    def _render_task_edit(self, task_id, form_data, errors=None, conflicts=()):
        try:
            tasks = self.tasks.list(g.current_user.id)
        except DomainError:
            tasks = []
        return render_template(
            "tasks.html", user=g.current_user, tasks=tasks,
            filters={"status": "", "priority": "", "due_from": "", "due_to": ""},
            form_data=form_data, errors=errors or {}, conflicts=conflicts,
            edit_id=task_id, priorities=list(TaskPriority), statuses=list(TaskStatus),
            datetime_local_value=datetime_local_value,
        )

    @login_required
    def update_task_status(self, task_id: str):
        try:
            self.tasks.update_status(
                g.current_user.id, task_id, request.form.get("status", "")
            )
            flash("Task status updated.", "success")
        except DomainError as exc:
            flash(str(exc), "error")
        return redirect(url_for("scheduling.tasks_page"))

    @login_required
    def delete_task(self, task_id: str):
        try:
            self.tasks.delete(
                g.current_user.id, task_id,
                confirmed=request.form.get("confirmed") == "yes",
            )
            flash("Task permanently deleted.", "success")
        except DomainError as exc:
            flash(str(exc), "error")
        return redirect(url_for("scheduling.tasks_page"))

    @staticmethod
    def _form_datetime(field: str):
        value = request.form.get(field, "")
        if not value.strip():
            raise ValidationError("This field is required.", field)
        try:
            return parse_browser_local_datetime(
                value, request.form.get("device_timezone_offset")
            )
        except ValueError as exc:
            raise ValidationError(str(exc), field) from exc

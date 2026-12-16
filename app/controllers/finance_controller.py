"""MVC controller for UC-12 through UC-16 (budgets, expenses and alerts)."""

from datetime import date
from decimal import Decimal

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.controllers.decorators import login_required
from app.domain_errors import DomainError
from app.services.budget_service import BudgetService
from app.services.expense_service import ExpenseService


class FinanceController:
    def __init__(self, budgets: BudgetService, expenses: ExpenseService):
        self.budgets = budgets
        self.expenses = expenses
        self.blueprint = Blueprint("finance", __name__)
        self._register_routes()

    def _register_routes(self) -> None:
        routes = [
            ("/finance", self.finance_page, ["GET"], "finance_page"),
            ("/finance/budgets", self.budgets_page, ["GET", "POST"], "budgets_page"),
            ("/finance/budgets/<budget_id>/edit", self.edit_budget, ["GET", "POST"], "edit_budget"),
            ("/finance/budgets/<budget_id>/delete", self.delete_budget, ["POST"], "delete_budget"),
            ("/finance/expenses", self.expenses_page, ["GET", "POST"], "expenses_page"),
            ("/finance/expenses/<expense_id>/edit", self.edit_expense, ["GET", "POST"], "edit_expense"),
            ("/finance/expenses/<expense_id>/delete", self.delete_expense, ["POST"], "delete_expense"),
            ("/finance/status", self.budget_status_page, ["GET"], "budget_status_page"),
        ]
        for rule, view, methods, endpoint in routes:
            self.blueprint.add_url_rule(rule, view_func=view, methods=methods, endpoint=endpoint)

    @login_required
    def finance_page(self):
        owner_id = g.current_user.id
        statuses = self.budgets.statuses(owner_id)
        recent_expenses = self.expenses.list(owner_id)[:6]
        alerts = self.budgets.alerts(owner_id)[:5]
        return render_template(
            "finance.html", user=g.current_user, budget_statuses=statuses,
            recent_expenses=recent_expenses, alerts=alerts,
        )

    @login_required
    def budgets_page(self):
        if request.method == "POST":
            form_data = request.form.to_dict()
            try:
                self.budgets.create(
                    owner_id=g.current_user.id,
                    period_start=form_data.get("period_start", ""),
                    period_end=form_data.get("period_end", ""),
                    category=form_data.get("category"),
                    amount=form_data.get("amount", ""),
                    alert_threshold=form_data.get("alert_threshold", "80"),
                )
                flash("Budget created and spending recalculated.", "success")
                return redirect(url_for("finance.budgets_page"))
            except DomainError as exc:
                errors = {exc.field or "_form": str(exc)}
                return self._render_budgets(form_data=form_data, errors=errors)
        return self._render_budgets()

    @login_required
    def edit_budget(self, budget_id: str):
        if request.method == "GET":
            try:
                budget = self.budgets.get(g.current_user.id, budget_id)
            except DomainError as exc:
                flash(str(exc), "error")
                return redirect(url_for("finance.budgets_page"))
            return self._render_budgets(
                edit_id=budget_id,
                form_data={
                    "period_start": budget.period_start.isoformat(),
                    "period_end": budget.period_end.isoformat(),
                    "category": budget.category or "",
                    "amount": str(budget.amount),
                    "alert_threshold": str(budget.alert_threshold),
                },
            )

        form_data = request.form.to_dict()
        try:
            self.budgets.update(
                owner_id=g.current_user.id, budget_id=budget_id,
                period_start=form_data.get("period_start", ""),
                period_end=form_data.get("period_end", ""),
                category=form_data.get("category"), amount=form_data.get("amount", ""),
                alert_threshold=form_data.get("alert_threshold", "80"),
            )
            flash("Budget updated. Its alert state was reset and spending recalculated.", "success")
            return redirect(url_for("finance.budgets_page"))
        except DomainError as exc:
            return self._render_budgets(
                edit_id=budget_id, form_data=form_data,
                errors={exc.field or "_form": str(exc)},
            )

    @login_required
    def delete_budget(self, budget_id: str):
        try:
            self.budgets.delete(
                g.current_user.id, budget_id,
                confirmed=request.form.get("confirmed") == "yes",
            )
            flash("Budget deleted. Recorded expenses were retained as unbudgeted records.", "success")
        except DomainError as exc:
            flash(str(exc), "error")
        return redirect(url_for("finance.budgets_page"))

    @login_required
    def expenses_page(self):
        if request.method == "POST":
            form_data = request.form.to_dict()
            try:
                result = self.expenses.create(
                    owner_id=g.current_user.id,
                    amount=form_data.get("amount", ""),
                    expense_date=form_data.get("expense_date", ""),
                    category=form_data.get("category", ""),
                    description=form_data.get("description"),
                )
                flash("Expense recorded and affected budgets recalculated.", "success")
                self._flash_alerts(result.alerts)
                return redirect(url_for("finance.expenses_page"))
            except DomainError as exc:
                return self._render_expenses(
                    form_data=form_data,
                    errors={exc.field or "_form": str(exc)},
                )
        return self._render_expenses()

    @login_required
    def edit_expense(self, expense_id: str):
        if request.method == "GET":
            try:
                expense = self.expenses.get(g.current_user.id, expense_id)
            except DomainError as exc:
                flash(str(exc), "error")
                return redirect(url_for("finance.expenses_page"))
            return self._render_expenses(
                edit_id=expense_id,
                form_data={
                    "amount": str(expense.amount),
                    "expense_date": expense.expense_date.isoformat(),
                    "category": expense.category,
                    "description": expense.description or "",
                },
            )

        form_data = request.form.to_dict()
        try:
            result = self.expenses.update(
                owner_id=g.current_user.id, expense_id=expense_id,
                amount=form_data.get("amount", ""),
                expense_date=form_data.get("expense_date", ""),
                category=form_data.get("category", ""),
                description=form_data.get("description"),
            )
            flash("Expense updated and affected budgets recalculated.", "success")
            self._flash_alerts(result.alerts)
            return redirect(url_for("finance.expenses_page"))
        except DomainError as exc:
            return self._render_expenses(
                edit_id=expense_id, form_data=form_data,
                errors={exc.field or "_form": str(exc)},
            )

    @login_required
    def delete_expense(self, expense_id: str):
        try:
            self.expenses.delete(
                g.current_user.id, expense_id,
                confirmed=request.form.get("confirmed") == "yes",
            )
            flash("Expense deleted and affected budgets recalculated.", "success")
        except DomainError as exc:
            flash(str(exc), "error")
        return redirect(url_for("finance.expenses_page"))

    @login_required
    def budget_status_page(self):
        owner_id = g.current_user.id
        return render_template(
            "budget_status.html", user=g.current_user,
            budget_statuses=self.budgets.statuses(owner_id),
            alerts=self.budgets.alerts(owner_id), today=date.today(),
        )

    def _render_budgets(self, edit_id=None, form_data=None, errors=None):
        owner_id = g.current_user.id
        return render_template(
            "budgets.html", user=g.current_user,
            budget_statuses=self.budgets.statuses(owner_id),
            form_data=form_data or {}, errors=errors or {}, edit_id=edit_id,
        )

    def _render_expenses(self, edit_id=None, form_data=None, errors=None):
        owner_id = g.current_user.id
        filters = {
            "start_date": request.args.get("start_date", ""),
            "end_date": request.args.get("end_date", ""),
            "category": request.args.get("category", ""),
        }
        if form_data is not None:
            selected = form_data.get("expense_date", "")
            if selected and not filters["start_date"]:
                filters["start_date"] = selected
                filters["end_date"] = selected
        try:
            expenses = self.expenses.list(
                owner_id, filters["start_date"] or None,
                filters["end_date"] or None, filters["category"] or None,
            )
        except DomainError:
            expenses = self.expenses.list(owner_id)
            filters = {"start_date": "", "end_date": "", "category": ""}
        total = sum((item.amount for item in expenses), Decimal("0"))
        return render_template(
            "expenses.html", user=g.current_user, expenses=expenses, total=total,
            filters=filters, form_data=form_data or {}, errors=errors or {}, edit_id=edit_id,
        )

    @staticmethod
    def _flash_alerts(alerts) -> None:
        for alert in alerts:
            if alert.alert_type.value == "OverBudget":
                flash("Over-budget alert: spending has reached the budget limit.", "error")
            else:
                label = f" for {alert.category}" if alert.category else ""
                flash(f"Budget threshold reached{label}.", "warning")

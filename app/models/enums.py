"""Enumerations constrained by the Personal Assistant Application specification."""

from enum import Enum


class TaskPriority(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class TaskStatus(str, Enum):
    NOT_STARTED = "Not Started"
    IN_PROGRESS = "In Progress"
    COMPLETED = "Completed"


class GoalStatus(str, Enum):
    ACTIVE = "Active"
    PENDING_COMPLETION = "PendingCompletion"
    COMPLETED = "Completed"


class NotificationOffset(str, Enum):
    NONE = "None"
    FIVE_MINUTES = "5 minutes"
    ONE_HOUR = "1 hour"
    ONE_DAY = "1 day"

    @property
    def minutes(self) -> int:
        return {
            NotificationOffset.NONE: 0,
            NotificationOffset.FIVE_MINUTES: 5,
            NotificationOffset.ONE_HOUR: 60,
            NotificationOffset.ONE_DAY: 1440,
        }[self]


class BudgetState(str, Enum):
    ACTIVE = "Active"
    THRESHOLD_REACHED = "ThresholdReached"
    OVER_BUDGET = "OverBudget"


class BudgetAlertType(str, Enum):
    THRESHOLD = "Threshold"
    OVER_BUDGET = "OverBudget"

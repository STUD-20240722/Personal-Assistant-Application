"""Abstract schedule item shared by Appointment, Task and Event.

This follows the inheritance shown in Section 11. Common fields/identity live here;
concrete types provide their own scheduling semantics through polymorphism.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


@dataclass(slots=True)
class ScheduleItem(ABC):
    id: str
    title: str
    owner_id: str

    @abstractmethod
    def start_datetime(self) -> datetime:
        """Return the datetime used as the start/anchor for scheduling checks."""
        raise NotImplementedError

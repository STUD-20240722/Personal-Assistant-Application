"""Value object describing an advisory scheduling conflict."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class SchedulingConflict:
    kind: str
    record_id: str
    title: str
    start: datetime
    end: datetime | None = None

    @property
    def description(self) -> str:
        if self.end is None:
            return f"{self.kind}: {self.title} at {self.start:%Y-%m-%d %H:%M}"
        return (
            f"{self.kind}: {self.title} "
            f"({self.start:%Y-%m-%d %H:%M}–{self.end:%H:%M})"
        )

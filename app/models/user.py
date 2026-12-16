"""User domain entity. Passwords are represented only by a one-way hash."""

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(slots=True)
class User:
    id: str
    email: str
    password_hash: str
    display_name: str
    created_at: str
    updated_at: str

    @classmethod
    def create(cls, email: str, password_hash: str, display_name: str) -> "User":
        now = utc_now_iso()
        return cls(
            id=str(uuid4()),
            email=email.strip().casefold(),
            password_hash=password_hash,
            display_name=display_name.strip(),
            created_at=now,
            updated_at=now,
        )

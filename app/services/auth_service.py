"""Account use cases: registration, authentication, profile and password changes."""

import re

from app.domain_errors import (
    AuthenticationError, DuplicateEmailError, NotFoundError, ValidationError,
)
from app.models.user import User, utc_now_iso
from app.repositories.ports import PasswordHasherPort, UserRepositoryPort


class AuthService:
    PASSWORD_MIN_LENGTH = 8
    EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

    def __init__(self, users: UserRepositoryPort, password_hasher: PasswordHasherPort):
        self._users = users
        self._password_hasher = password_hasher

    @classmethod
    def validate_password(cls, password: str) -> None:
        if len(password) < cls.PASSWORD_MIN_LENGTH:
            raise ValidationError("Password must be at least 8 characters.", "password")
        if not re.search(r"[A-Za-z]", password):
            raise ValidationError("Password must contain at least one letter.", "password")
        if not re.search(r"\d", password):
            raise ValidationError("Password must contain at least one digit.", "password")

    @classmethod
    def normalize_email(cls, email: str) -> str:
        value = (email or "").strip().casefold()
        if not cls.EMAIL_PATTERN.match(value):
            raise ValidationError("Please enter a valid email.", "email")
        return value

    def register(self, email: str, password: str, display_name: str, confirm_password: str | None = None) -> User:
        normalized_email = self.normalize_email(email)
        name = (display_name or "").strip()
        if not name:
            raise ValidationError("Display name is required.", "display_name")
        self.validate_password(password or "")
        if confirm_password is not None and password != confirm_password:
            raise ValidationError("Passwords do not match.", "confirm_password")
        if self._users.find_by_email(normalized_email) is not None:
            raise DuplicateEmailError("An account with this email already exists.")
        password_hash = self._password_hasher.hash(password)
        return self._users.add(User.create(normalized_email, password_hash, name))

    def authenticate(self, email: str, password: str) -> User:
        # Same externally visible error for unknown email and incorrect password (C-07).
        normalized_email = (email or "").strip().casefold()
        user = self._users.find_by_email(normalized_email) if self.EMAIL_PATTERN.match(normalized_email) else None
        if user is None or not self._password_hasher.verify(password or "", user.password_hash):
            raise AuthenticationError("Invalid email or password.")
        return user

    def update_profile(self, user_id: str, display_name: str) -> User:
        name = (display_name or "").strip()
        if not name:
            raise ValidationError("Display name is required.", "display_name")
        if self._users.find_by_id(user_id) is None:
            raise NotFoundError("User account was not found.")
        return self._users.update_profile(user_id, name, utc_now_iso())

    def change_password(self, user_id: str, current_password: str, new_password: str,
                        confirm_password: str | None = None) -> None:
        user = self._users.find_by_id(user_id)
        if user is None:
            raise NotFoundError("User account was not found.")
        if not self._password_hasher.verify(current_password or "", user.password_hash):
            raise ValidationError("Current password is incorrect.", "current_password")
        self.validate_password(new_password or "")
        if confirm_password is not None and new_password != confirm_password:
            raise ValidationError("Passwords do not match.", "confirm_password")
        new_hash = self._password_hasher.hash(new_password)
        self._users.update_password_hash(user_id, new_hash, utc_now_iso())

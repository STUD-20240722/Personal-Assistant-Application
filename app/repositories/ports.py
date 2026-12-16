"""Repository and service ports used for Dependency Inversion."""

from abc import ABC, abstractmethod
from app.models.user import User


class UserRepositoryPort(ABC):
    @abstractmethod
    def find_by_email(self, email: str) -> User | None: ...

    @abstractmethod
    def find_by_id(self, user_id: str) -> User | None: ...

    @abstractmethod
    def add(self, user: User) -> User: ...

    @abstractmethod
    def update_profile(self, user_id: str, display_name: str, updated_at: str) -> User: ...

    @abstractmethod
    def update_password_hash(self, user_id: str, password_hash: str, updated_at: str) -> None: ...


class PasswordHasherPort(ABC):
    @abstractmethod
    def hash(self, raw_password: str) -> str: ...

    @abstractmethod
    def verify(self, raw_password: str, password_hash: str) -> bool: ...

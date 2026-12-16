"""Application-level exceptions translated into safe UI messages by controllers."""


class DomainError(Exception):
    """Base class for expected business-rule failures."""


class ValidationError(DomainError):
    def __init__(self, message: str, field: str | None = None):
        super().__init__(message)
        self.field = field


class DuplicateEmailError(DomainError):
    pass


class AuthenticationError(DomainError):
    """Deliberately generic: must not disclose whether an email is registered."""


class NotFoundError(DomainError):
    pass

"""Domain exceptions for URL Shortener."""

class DomainException(Exception):
    """Base exception for all domain-level errors."""
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class InvalidURLError(DomainException):
    """Raised when a destination URL fails validation."""
    pass


class InvalidAliasError(DomainException):
    """Raised when a custom alias is invalid or reserved."""
    pass


class AliasAlreadyExistsError(DomainException):
    """Raised when a short code or custom alias is already in use."""
    pass


class LinkNotFoundError(DomainException):
    """Raised when a short code does not exist."""
    pass


class LinkExpiredError(DomainException):
    """Raised when an accessed link has expired."""
    pass


class LinkDisabledError(DomainException):
    """Raised when an accessed link is disabled (is_active is False)."""
    pass


class RateLimitExceededError(DomainException):
    """Raised when a client exceeds the allowed request rate."""
    pass

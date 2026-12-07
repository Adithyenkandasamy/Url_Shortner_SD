"""Alias validation value object."""

import re
from app.domain.exceptions import InvalidAliasError

ALIAS_REGEX = re.compile(r"^[a-zA-Z0-9_-]{3,32}$")

RESERVED_ROUTES = frozenset({
    "healthz",
    "readyz",
    "api",
    "docs",
    "redoc",
    "openapi.json",
    "admin",
    "metrics",
    "favicon.ico",
    "robots.txt",
    "static",
    "ui",
    "v1",
})


class AliasValidator:
    """Validates custom aliases."""

    @classmethod
    def validate(cls, alias: str) -> str:
        """Validate a custom alias.

        Args:
            alias: The requested alias string.

        Returns:
            The validated alias string.

        Raises:
            InvalidAliasError: If the alias format is invalid or is a reserved route.
        """
        if not alias or not isinstance(alias, str):
            raise InvalidAliasError("Alias must be a non-empty string between 3 and 32 characters")

        alias = alias.strip()

        if alias.lower() in RESERVED_ROUTES:
            raise InvalidAliasError(f"The alias '{alias}' is a reserved route and cannot be used")

        if not ALIAS_REGEX.match(alias):
            raise InvalidAliasError(
                "Alias must be 3-32 characters long and contain only letters, numbers, hyphens, and underscores"
            )

        return alias

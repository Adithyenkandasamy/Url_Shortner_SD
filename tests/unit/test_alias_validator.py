"""Unit tests for AliasValidator."""

import pytest
from app.domain.exceptions import InvalidAliasError
from app.domain.value_objects.alias_validator import AliasValidator


class TestAliasValidator:
    """Test suite for AliasValidator."""

    def test_valid_aliases(self):
        valid = ["abc", "my-link", "custom_123", "Cool_Link-99", "A1b2C3d4E5", "xyz"]
        for alias in valid:
            assert AliasValidator.validate(alias) == alias

    def test_alias_too_short(self):
        for short in ["a", "ab"]:
            with pytest.raises(InvalidAliasError, match="3-32 characters"):
                AliasValidator.validate(short)

    def test_alias_too_long(self):
        too_long = "a" * 33
        with pytest.raises(InvalidAliasError, match="3-32 characters"):
            AliasValidator.validate(too_long)

    def test_alias_invalid_characters(self):
        invalid = ["my link", "link!", "user@domain", "link.html", "a+b", "test/1"]
        for item in invalid:
            with pytest.raises(InvalidAliasError, match="letters, numbers, hyphens, and underscores"):
                AliasValidator.validate(item)

    def test_reserved_routes_rejected(self):
        reserved = [
            "healthz", "readyz", "api", "docs", "redoc", "openapi.json", "admin", "metrics", "favicon.ico", "robots.txt"
        ]
        for word in reserved:
            with pytest.raises(InvalidAliasError, match="reserved route"):
                AliasValidator.validate(word)
            # Case insensitivity for reserved routes
            with pytest.raises(InvalidAliasError, match="reserved route"):
                AliasValidator.validate(word.upper())

    def test_empty_or_non_string_alias(self):
        with pytest.raises(InvalidAliasError, match="non-empty string"):
            AliasValidator.validate("")
        with pytest.raises(InvalidAliasError, match="non-empty string"):
            AliasValidator.validate(None)  # type: ignore

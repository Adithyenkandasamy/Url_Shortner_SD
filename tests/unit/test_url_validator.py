"""Unit tests for URLValidator."""

from unittest.mock import patch
import pytest
from app.domain.exceptions import InvalidURLError
from app.domain.value_objects.url_validator import URLValidator


class TestURLValidator:
    """Test suite for URLValidator."""

    def test_valid_http_and_https_urls(self):
        valid_urls = [
            ("http://example.com", "http://example.com/"),
            ("https://example.com", "https://example.com/"),
            ("https://example.com/path/to/page?query=param#hash", "https://example.com/path/to/page?query=param#hash"),
            ("HTTP://EXAMPLE.COM/Page", "http://example.com/Page"),
            ("https://sub.domain.co.uk:8080/path", "https://sub.domain.co.uk:8080/path"),
        ]
        for url, expected in valid_urls:
            assert URLValidator.validate(url) == expected

    def test_invalid_scheme_raises_error(self):
        invalid_schemes = [
            "ftp://example.com",
            "javascript:alert(1)",
            "data:text/html,<h1>test</h1>",
            "file:///etc/passwd",
            "vbscript:msgbox(1)",
            "mailto:user@example.com",
            "//example.com",
        ]
        for url in invalid_schemes:
            with pytest.raises(InvalidURLError, match="Invalid URL scheme"):
                URLValidator.validate(url)

    def test_empty_or_non_string_url_raises_error(self):
        with pytest.raises(InvalidURLError, match="non-empty string"):
            URLValidator.validate("")
        with pytest.raises(InvalidURLError, match="non-empty string"):
            URLValidator.validate(None)  # type: ignore

    def test_missing_host_raises_error(self):
        with pytest.raises(InvalidURLError, match="valid domain or host"):
            URLValidator.validate("https://")
        with pytest.raises(InvalidURLError, match="valid domain or host"):
            URLValidator.validate("https:///path")

    def test_embedded_credentials_raises_error(self):
        with pytest.raises(InvalidURLError, match="embedded credentials"):
            URLValidator.validate("https://user:pass@example.com/page")
        with pytest.raises(InvalidURLError, match="embedded credentials"):
            URLValidator.validate("http://admin@example.com")

    def test_url_exceeds_max_length_raises_error(self):
        long_url = "https://example.com/" + "a" * 2050
        with pytest.raises(InvalidURLError, match="maximum length"):
            URLValidator.validate(long_url)

    def test_url_with_control_characters_raises_error(self):
        with pytest.raises(InvalidURLError, match="control characters"):
            URLValidator.validate("https://example.com/path\n")
        with pytest.raises(InvalidURLError, match="control characters"):
            URLValidator.validate("https://example.com/path\r/test")

    def test_invalid_port_raises_error(self):
        with pytest.raises(InvalidURLError, match="Invalid URL port"):
            URLValidator.validate("https://example.com:999999/path")

    def test_port_zero_and_urlparse_error(self):
        with pytest.raises(InvalidURLError, match="Invalid URL port"):
            URLValidator.validate("https://example.com:0/path")

        with patch("app.domain.value_objects.url_validator.urlparse", side_effect=ValueError("bad")):
            with pytest.raises(InvalidURLError, match="Malformed URL"):
                URLValidator.validate("https://example.com")

"""URL validation and normalization value object."""

from urllib.parse import urlparse, urlunparse
from app.domain.exceptions import InvalidURLError

ALLOWED_SCHEMES = frozenset({"http", "https"})
MAX_URL_LENGTH = 2048


class URLValidator:
    """Validates and sanitizes long URLs."""

    @classmethod
    def validate(cls, url: str) -> str:
        """Validate destination URL.

        Args:
            url: The destination URL string to validate.

        Returns:
            Normalized URL string.

        Raises:
            InvalidURLError: If the URL is empty, exceeds maximum length,
                             has an unsupported scheme, includes user credentials,
                             contains invalid whitespace/control characters,
                             or has a missing/malformed host.
        """
        if not url or not isinstance(url, str):
            raise InvalidURLError("URL must be a non-empty string")

        if any(c in url for c in ("\r", "\n", "\t", " ")):
            raise InvalidURLError("URL contains invalid control characters or whitespace")

        url = url.strip()

        if len(url) > MAX_URL_LENGTH:
            raise InvalidURLError(f"URL exceeds maximum length of {MAX_URL_LENGTH} characters")

        try:
            parsed = urlparse(url)
        except Exception as exc:
            raise InvalidURLError(f"Malformed URL: {exc}") from exc

        # Scheme check
        scheme = (parsed.scheme or "").lower()
        if scheme not in ALLOWED_SCHEMES:
            raise InvalidURLError(
                f"Invalid URL scheme '{scheme}'. Only HTTP and HTTPS are permitted."
            )

        # Host / Netloc check
        if not parsed.netloc:
            raise InvalidURLError("URL must contain a valid domain or host")

        # Credential check (disallow embedded username/password)
        if parsed.username or parsed.password:
            raise InvalidURLError("URLs with embedded credentials (user:pass@host) are rejected for security")

        # Port validation if present
        try:
            if parsed.port is not None and not (1 <= parsed.port <= 65535):
                raise InvalidURLError(f"Invalid URL port: {parsed.port}")
        except ValueError as exc:
            raise InvalidURLError(f"Invalid URL port: {exc}") from exc

        # Normalization: lower-case scheme and netloc, keep path and query as-is
        normalized_netloc = parsed.netloc.lower()
        normalized = urlunparse((
            scheme,
            normalized_netloc,
            parsed.path or "/",
            parsed.params,
            parsed.query,
            parsed.fragment
        ))

        return normalized

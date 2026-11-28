"""API schemas package."""

from app.api.v1.schemas.url import (
    CreateURLRequest,
    UpdateURLRequest,
    URLResponseData,
    StandardResponse,
)
from app.api.v1.schemas.analytics import AnalyticsResponseData

__all__ = [
    "CreateURLRequest",
    "UpdateURLRequest",
    "URLResponseData",
    "StandardResponse",
    "AnalyticsResponseData",
]

"""Pydantic schemas for URL endpoints."""

from datetime import datetime
from typing import Generic, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")


class CreateURLRequest(BaseModel):
    """Payload for creating a shortened URL."""

    long_url: str = Field(
        ...,
        description="The destination URL to shorten",
        json_schema_extra={"example": "https://example.com/products"},
    )
    custom_alias: str | None = Field(
        None,
        description="Optional custom alias (3-32 alphanumeric/hyphen/underscore characters)",
        json_schema_extra={"example": "my-product-link"},
    )
    expires_at: datetime | None = Field(
        None,
        description="Optional UTC timestamp when link expires",
        json_schema_extra={"example": "2027-12-31T23:59:59Z"},
    )


class UpdateURLRequest(BaseModel):
    """Payload for updating a shortened URL."""

    long_url: str | None = Field(
        None,
        description="Updated destination URL",
        json_schema_extra={"example": "https://example.com/new-destination"},
    )
    expires_at: datetime | None = Field(
        None,
        description="Updated expiration timestamp (pass null or future datetime)",
    )
    is_active: bool | None = Field(
        None,
        description="Enable or disable the shortened URL",
    )


class URLResponseData(BaseModel):
    """Data payload returned for URL details."""

    short_code: str
    short_url: str
    long_url: str
    created_at: datetime | None = None
    updated_at: datetime | None = None
    expires_at: datetime | None = None
    is_active: bool = True


class StandardResponse(BaseModel, Generic[T]):
    """Standard API response wrapper."""

    success: bool
    data: T | None = None
    error: dict | None = None

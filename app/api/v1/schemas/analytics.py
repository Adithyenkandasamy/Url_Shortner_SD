"""Pydantic schemas for analytics endpoints."""

from pydantic import BaseModel


class ItemCount(BaseModel):
    name: str
    count: int


class ReferrerCount(BaseModel):
    referrer: str
    count: int


class DeviceCount(BaseModel):
    device: str
    count: int


class BrowserCount(BaseModel):
    browser: str
    count: int


class OSCount(BaseModel):
    os: str
    count: int


class AnalyticsResponseData(BaseModel):
    """Analytics statistics for a shortened URL."""

    short_code: str
    total_clicks: int
    first_click: str | None = None
    last_click: str | None = None
    referrers: list[ReferrerCount] = []
    devices: list[DeviceCount] = []
    browsers: list[BrowserCount] = []
    operating_systems: list[OSCount] = []

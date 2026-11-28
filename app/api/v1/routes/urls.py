"""URL management and analytics endpoints."""

from typing import Annotated
from fastapi import APIRouter, Depends, status
from app.core.config import settings
from app.api.dependencies import (
    get_url_service,
    get_analytics_service,
    check_rate_limit,
)
from app.api.v1.schemas.url import (
    CreateURLRequest,
    UpdateURLRequest,
    URLResponseData,
    StandardResponse,
)
from app.api.v1.schemas.analytics import AnalyticsResponseData
from app.domain.entities.short_url import ShortURL
from app.services.url_service import URLService
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/urls", tags=["URLs"])


def format_url_response(url: ShortURL) -> URLResponseData:
    """Format domain ShortURL entity into API response schema."""
    return URLResponseData(
        short_code=url.short_code,
        short_url=f"{settings.BASE_URL}/{url.short_code}",
        long_url=url.long_url,
        created_at=url.created_at,
        updated_at=url.updated_at,
        expires_at=url.expires_at,
        is_active=url.is_active,
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponse[URLResponseData],
    dependencies=[Depends(check_rate_limit)],
    summary="Create shortened URL",
)
async def create_url(
    payload: CreateURLRequest,
    url_service: Annotated[URLService, Depends(get_url_service)],
) -> StandardResponse[URLResponseData]:
    """Create a new shortened URL with optional custom alias and expiration."""
    url = await url_service.create_url(
        long_url=payload.long_url,
        custom_alias=payload.custom_alias,
        expires_at=payload.expires_at,
    )
    return StandardResponse(success=True, data=format_url_response(url))


@router.get(
    "/{short_code}",
    response_model=StandardResponse[URLResponseData],
    dependencies=[Depends(check_rate_limit)],
    summary="Retrieve URL metadata",
)
async def get_url(
    short_code: str,
    url_service: Annotated[URLService, Depends(get_url_service)],
) -> StandardResponse[URLResponseData]:
    """Retrieve details for a shortened URL."""
    url = await url_service.get_url(short_code)
    return StandardResponse(success=True, data=format_url_response(url))


@router.patch(
    "/{short_code}",
    response_model=StandardResponse[URLResponseData],
    dependencies=[Depends(check_rate_limit)],
    summary="Update URL configuration",
)
async def update_url(
    short_code: str,
    payload: UpdateURLRequest,
    url_service: Annotated[URLService, Depends(get_url_service)],
) -> StandardResponse[URLResponseData]:
    """Update destination URL, active status, or expiration."""
    url = await url_service.update_url(
        short_code=short_code,
        long_url=payload.long_url,
        expires_at=payload.expires_at,
        is_active=payload.is_active,
    )
    return StandardResponse(success=True, data=format_url_response(url))


@router.delete(
    "/{short_code}",
    response_model=StandardResponse[dict],
    dependencies=[Depends(check_rate_limit)],
    summary="Delete shortened URL",
)
async def delete_url(
    short_code: str,
    url_service: Annotated[URLService, Depends(get_url_service)],
) -> StandardResponse[dict]:
    """Delete a shortened URL."""
    await url_service.delete_url(short_code)
    return StandardResponse(
        success=True,
        data={"message": f"Short URL '{short_code}' has been successfully deleted."},
    )


@router.get(
    "/{short_code}/stats",
    response_model=StandardResponse[AnalyticsResponseData],
    dependencies=[Depends(check_rate_limit)],
    summary="Retrieve URL click analytics",
)
async def get_url_stats(
    short_code: str,
    analytics_service: Annotated[AnalyticsService, Depends(get_analytics_service)],
) -> StandardResponse[AnalyticsResponseData]:
    """Retrieve aggregate click analytics for a shortened URL."""
    stats = await analytics_service.get_stats(short_code)
    return StandardResponse(success=True, data=AnalyticsResponseData(**stats))

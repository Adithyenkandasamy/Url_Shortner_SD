"""Redirection endpoint."""

from typing import Annotated
from fastapi import APIRouter, Depends, Header, Response, status
from app.api.dependencies import get_redirect_service
from app.services.redirect_service import RedirectService

router = APIRouter(tags=["Redirects"])


@router.get(
    "/{short_code}",
    status_code=status.HTTP_302_FOUND,
    summary="Resolve and redirect to destination URL",
    responses={
        302: {"description": "Redirecting to destination URL"},
        404: {"description": "Short code not found or expired"},
    },
)
async def redirect_to_long_url(
    short_code: str,
    redirect_service: Annotated[RedirectService, Depends(get_redirect_service)],
    user_agent: Annotated[str | None, Header()] = None,
    referer: Annotated[str | None, Header()] = None,
) -> Response:
    """Resolve a short code and redirect with HTTP 302 Found."""
    destination = await redirect_service.resolve(
        short_code=short_code,
        user_agent=user_agent,
        referer=referer,
    )
    return Response(
        status_code=status.HTTP_302_FOUND,
        headers={"Location": destination, "Cache-Control": "private, max-age=90"},
    )

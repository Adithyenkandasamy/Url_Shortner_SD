"""API v1 routes package."""

from app.api.v1.routes.urls import router as urls_router
from app.api.v1.routes.redirects import router as redirects_router
from app.api.v1.routes.health import router as health_router

__all__ = ["urls_router", "redirects_router", "health_router"]

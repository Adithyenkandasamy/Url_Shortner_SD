"""Main FastAPI application entry point."""

import time
import uuid
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.middleware.base import BaseHTTPMiddleware
from app.core.config import settings
from app.core.lifespan import lifespan
from app.core.logging import correlation_id_ctx, logger
from app.api.exception_handlers import register_exception_handlers
from app.api.v1.routes import urls_router, redirects_router, health_router


class CorrelationIdAndLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware for request correlation IDs and access latency logging."""

    async def dispatch(self, request: Request, call_next):
        corr_id = request.headers.get("x-correlation-id") or request.headers.get("x-request-id") or str(uuid.uuid4())
        token = correlation_id_ctx.set(corr_id)

        start_time = time.perf_counter()
        # PerfCounter() - is used because it provides a more accurate measurement of elapsed time than time.time(). It is more accurate than time.time() because it uses the highest available resolution timer. In Other Words , it provides a more precise measurement of the time taken by the request to complete.
        try:
            response = await call_next(request)
            duration_ms = (time.perf_counter() - start_time) * 1000.0

            # Attach correlation ID to response headers
            response.headers["X-Correlation-ID"] = corr_id

            # Avoid spamming access logs for health probes
            if request.url.path not in {"/healthz", "/readyz"}:
                logger.info(
                    "%s %s -> status=%d duration=%.2fms",
                    request.method,
                    request.url.path,
                    response.status_code,
                    duration_ms,
                    extra={
                        "http_method": request.method,
                        "path": request.url.path,
                        "status_code": response.status_code,
                        "duration_ms": duration_ms,
                    },
                )
            return response
        finally:
            correlation_id_ctx.reset(token)
            # We need to Do this Above to ensure the correlation ID is properly reset after each request.


def create_app() -> FastAPI:
    """Application factory."""
    app = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Location", "X-Correlation-ID"],
    )
    app.add_middleware(CorrelationIdAndLoggingMiddleware)

    # Exception Handlers
    register_exception_handlers(app)

    @app.get("/", include_in_schema=False)
    async def root():
        return {
            "name": settings.PROJECT_NAME,
            "version": settings.VERSION,
            "ui_url": "/ui",
            "docs_url": "/docs",
            "redoc_url": "/redoc",
            "health_url": "/healthz",
            "api_urls": "/api/v1/urls",
        }

    @app.get("/ui", include_in_schema=False)
    async def ui():
        return FileResponse(Path(__file__).parent / "static" / "index.html")

    # Routers
    app.include_router(health_router)
    app.include_router(urls_router, prefix="/api/v1")
    # Redirect router mounted at root level for /{short_code}
    app.include_router(redirects_router)

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, reload=settings.DEBUG)

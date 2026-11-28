"""Centralized HTTP exception handlers."""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.core.logging import logger
from app.domain.exceptions import (
    AliasAlreadyExistsError,
    DomainException,
    InvalidAliasError,
    InvalidURLError,
    LinkDisabledError,
    LinkExpiredError,
    LinkNotFoundError,
    RateLimitExceededError,
)


def register_exception_handlers(app: FastAPI) -> None:
    """Register all custom domain and HTTP exception handlers."""

    @app.exception_handler(InvalidURLError)
    async def invalid_url_handler(request: Request, exc: InvalidURLError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"success": False, "error": {"code": "INVALID_URL", "message": exc.message}},
        )

    @app.exception_handler(InvalidAliasError)
    async def invalid_alias_handler(request: Request, exc: InvalidAliasError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"success": False, "error": {"code": "INVALID_ALIAS", "message": exc.message}},
        )

    @app.exception_handler(AliasAlreadyExistsError)
    async def alias_exists_handler(request: Request, exc: AliasAlreadyExistsError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"success": False, "error": {"code": "ALIAS_EXISTS", "message": exc.message}},
        )

    @app.exception_handler(LinkNotFoundError)
    async def link_not_found_handler(request: Request, exc: LinkNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"success": False, "error": {"code": "LINK_NOT_FOUND", "message": exc.message}},
        )

    @app.exception_handler(LinkExpiredError)
    async def link_expired_handler(request: Request, exc: LinkExpiredError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"success": False, "error": {"code": "LINK_EXPIRED", "message": exc.message}},
        )

    @app.exception_handler(LinkDisabledError)
    async def link_disabled_handler(request: Request, exc: LinkDisabledError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"success": False, "error": {"code": "LINK_DISABLED", "message": exc.message}},
        )

    @app.exception_handler(RateLimitExceededError)
    async def rate_limit_handler(request: Request, exc: RateLimitExceededError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            headers={"Retry-After": "60"},
            content={"success": False, "error": {"code": "RATE_LIMIT_EXCEEDED", "message": exc.message}},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {"field": ".".join(str(loc) for loc in err["loc"]), "message": err["msg"]}
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"success": False, "error": {"code": "VALIDATION_ERROR", "details": errors}},
        )

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled server exception: %s", exc, exc_info=True)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "success": False,
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "An unexpected server error occurred.",
                },
            },
        )

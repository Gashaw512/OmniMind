import logging
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

from apps.api.body_limits import UploadRequestBodyLimitMiddleware
from apps.api.routes import router
from packages.core.config import get_settings
from packages.core.rate_limit import RateLimitUnavailable, limiter
from packages.identity.api_keys import identity_rate_limit_subject, inspect_key
from packages.identity.user_tokens import UserTokenVerifier

settings = get_settings()
logger = logging.getLogger("omnimind.http")
REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,128}$")


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    application.state.user_token_verifier = UserTokenVerifier.from_settings(settings)
    yield
    await limiter.close()


app = FastAPI(
    title="OmniMind API",
    version="0.1.0",
    description="Tenant-aware enterprise intelligence infrastructure API.",
    openapi_url="/v1/openapi.json",
    docs_url="/v1/docs",
    redoc_url="/v1/redoc",
    lifespan=lifespan,
)
app.include_router(router, prefix="/v1")


def _request_id(request: Request) -> str:
    proposed = request.headers.get("X-Request-ID", "")
    return proposed if REQUEST_ID_PATTERN.fullmatch(proposed) else str(uuid4())


def _error_response(request: Request, status_code: int, code: str, message: str) -> JSONResponse:
    request_id = getattr(request.state, "request_id", str(uuid4()))
    return JSONResponse(
        status_code=status_code,
        headers={"X-Request-ID": request_id},
        content={"error": {"code": code, "message": message}, "request_id": request_id},
    )


@app.middleware("http")
async def request_context(request: Request, call_next: RequestResponseEndpoint) -> Response:
    request_id = _request_id(request)
    request.state.request_id = request_id
    if request.url.path.startswith("/v1/") and request.url.path not in {
        "/v1/health",
        "/v1/ready",
        "/v1/openapi.json",
        "/v1/docs",
        "/v1/redoc",
    }:
        subject = request.client.host if request.client else "unknown"
        try:
            allowed, retry_after = await limiter.allow(subject)
        except RateLimitUnavailable:
            return _error_response(
                request,
                503,
                "rate_limit_backend_unavailable",
                "Request admission is temporarily unavailable",
            )
        if not allowed:
            rate_response = _error_response(
                request, 429, "rate_limit_exceeded", "Request rate limit exceeded"
            )
            rate_response.headers["Retry-After"] = str(retry_after)
            return rate_response
        user_token = request.headers.get("X-OmniMind-User-Token")
        authorization = request.headers.get("Authorization", "")
        if user_token is not None and authorization.startswith("Bearer "):
            key_material = inspect_key(authorization.removeprefix("Bearer ").strip())
            if key_material is not None:
                try:
                    identity_allowed, identity_retry_after = await limiter.allow(
                        f"user_identity:{identity_rate_limit_subject(*key_material)}"
                    )
                except RateLimitUnavailable:
                    return _error_response(
                        request,
                        503,
                        "rate_limit_backend_unavailable",
                        "Request admission is temporarily unavailable",
                    )
                if not identity_allowed:
                    rate_response = _error_response(
                        request, 429, "rate_limit_exceeded", "Request rate limit exceeded"
                    )
                    rate_response.headers["Retry-After"] = str(identity_retry_after)
                    return rate_response
    try:
        response = await call_next(request)
    except Exception as exc:
        logger.error(
            "request_failed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "exception_type": type(exc).__name__,
            },
        )
        response = _error_response(request, 500, "internal_error", "An internal error occurred")
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "request_complete",
        extra={
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
        },
    )
    return response


app.add_middleware(
    UploadRequestBodyLimitMiddleware,
    max_upload_bytes=settings.max_upload_bytes,
)


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException) -> JSONResponse:
    message = exc.detail if isinstance(exc.detail, str) else "Request failed"
    return _error_response(request, exc.status_code, f"http_{exc.status_code}", message)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, _: RequestValidationError) -> JSONResponse:
    return _error_response(request, 422, "invalid_request", "Request validation failed")


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error(
        "unhandled_request_error",
        extra={
            "request_id": getattr(request.state, "request_id", "unknown"),
            "exception_type": type(exc).__name__,
        },
    )
    return _error_response(request, 500, "internal_error", "An internal error occurred")

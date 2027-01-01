"""Early request-size enforcement for document uploads."""

from __future__ import annotations

import re
from uuid import uuid4

from fastapi import HTTPException
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

UPLOAD_PATH = re.compile(r"^/v1/knowledge-bases/[^/]+/documents/?$")
MULTIPART_OVERHEAD_LIMIT = 64 * 1024


class RequestBodyTooLarge(HTTPException):
    def __init__(self) -> None:
        super().__init__(status_code=413, detail="Request body exceeds the configured upload limit")


class UploadRequestBodyLimitMiddleware:
    """Bound upload request bytes before FastAPI parses multipart fields."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        max_upload_bytes: int,
        multipart_overhead_bytes: int = MULTIPART_OVERHEAD_LIMIT,
    ) -> None:
        self.app = app
        self.max_request_bytes = max_upload_bytes + multipart_overhead_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope.get("type") != "http"
            or scope.get("method") != "POST"
            or UPLOAD_PATH.fullmatch(str(scope.get("path", ""))) is None
        ):
            await self.app(scope, receive, send)
            return

        if self._declared_length_exceeds_limit(scope):
            await self._send_too_large(scope, receive, send)
            return

        bytes_received = 0

        async def limited_receive() -> Message:
            nonlocal bytes_received
            message = await receive()
            if message.get("type") == "http.request":
                bytes_received += len(message.get("body", b""))
                if bytes_received > self.max_request_bytes:
                    raise RequestBodyTooLarge()
            return message

        try:
            await self.app(scope, limited_receive, send)
        except RequestBodyTooLarge:
            await self._send_too_large(scope, receive, send)

    def _declared_length_exceeds_limit(self, scope: Scope) -> bool:
        for name, value in scope.get("headers", []):
            if name.lower() != b"content-length":
                continue
            try:
                declared_length = int(value)
            except (TypeError, ValueError):
                continue
            if declared_length > self.max_request_bytes:
                return True
        return False

    async def _send_too_large(self, scope: Scope, receive: Receive, send: Send) -> None:
        state = scope.get("state") or {}
        request_id = state.get("request_id") or str(uuid4())
        response = JSONResponse(
            status_code=413,
            headers={"X-Request-ID": request_id},
            content={
                "error": {
                    "code": "http_413",
                    "message": "Request body exceeds the configured upload limit",
                },
                "request_id": request_id,
            },
        )
        await response(scope, receive, send)

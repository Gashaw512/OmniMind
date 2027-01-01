import asyncio
from collections.abc import Iterable

from fastapi import FastAPI, Header, HTTPException, Request
from starlette.types import Message

from apps.api.body_limits import UploadRequestBodyLimitMiddleware


def make_app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(
        UploadRequestBodyLimitMiddleware,
        max_upload_bytes=4,
        multipart_overhead_bytes=2,
    )

    @app.post("/v1/knowledge-bases/{knowledge_base_id}/documents")
    async def upload(
        request: Request, authorization: str | None = Header(default=None)
    ) -> dict[str, int]:
        if authorization is None:
            raise HTTPException(status_code=401, detail="Bearer API key required")
        body = await request.body()
        return {"received": len(body)}

    return app


def invoke(
    app: FastAPI, chunks: Iterable[bytes], *, headers: list[tuple[bytes, bytes]] | None = None
) -> tuple[int, bytes]:
    return asyncio.run(_invoke(app, list(chunks), headers=headers or []))


async def _invoke(
    app: FastAPI, chunks: list[bytes], *, headers: list[tuple[bytes, bytes]]
) -> tuple[int, bytes]:
    chunk_index = 0
    response_status = 0
    response_body = bytearray()

    async def receive() -> Message:
        nonlocal chunk_index
        if chunk_index >= len(chunks):
            return {"type": "http.disconnect"}
        body = chunks[chunk_index]
        chunk_index += 1
        return {
            "type": "http.request",
            "body": body,
            "more_body": chunk_index < len(chunks),
        }

    async def send(message: Message) -> None:
        nonlocal response_status
        if message["type"] == "http.response.start":
            response_status = message["status"]
        elif message["type"] == "http.response.body":
            response_body.extend(message.get("body", b""))

    await app(
        {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": "/v1/knowledge-bases/00000000-0000-0000-0000-000000000001/documents",
            "raw_path": b"/v1/knowledge-bases/00000000-0000-0000-0000-000000000001/documents",
            "query_string": b"",
            "root_path": "",
            "headers": headers,
            "client": ("127.0.0.1", 12345),
            "server": ("testserver", 80),
            "state": {},
        },
        receive,
        send,
    )
    return response_status, bytes(response_body)


def test_upload_body_within_limit_is_accepted() -> None:
    status, body = invoke(
        make_app(),
        [b"123", b"456"],
        headers=[(b"authorization", b"Bearer test-key"), (b"content-length", b"6")],
    )
    assert status == 200
    assert b'"received":6' in body


def test_oversized_upload_body_is_rejected_from_content_length() -> None:
    status, body = invoke(
        make_app(),
        [b"1234567"],
        headers=[(b"authorization", b"Bearer test-key"), (b"content-length", b"7")],
    )
    assert status == 413
    assert b"http_413" in body


def test_chunked_or_misreported_upload_body_is_counted() -> None:
    for content_length in (None, b"1"):
        headers = [(b"authorization", b"Bearer test-key")]
        if content_length is not None:
            headers.append((b"content-length", content_length))
        status, _ = invoke(make_app(), [b"1234", b"567"], headers=headers)
        assert status == 413


def test_normal_unauthenticated_upload_keeps_authentication_response() -> None:
    status, body = invoke(make_app(), [b"123"])
    assert status == 401
    assert b"Bearer API key required" in body

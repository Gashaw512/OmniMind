"""Exercise the public knowledge workflow against a running Compose stack."""

from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path
from typing import cast
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE_URL = os.environ.get("OMNIMIND_SMOKE_BASE_URL", "http://127.0.0.1:8000")
SAMPLE_PATH = Path("examples/refund-policy.md")


def request(
    method: str,
    path: str,
    *,
    token: str | None = None,
    bootstrap_key: str | None = None,
    payload: dict[str, object] | None = None,
    body: bytes | None = None,
    content_type: str | None = None,
    expected_status: int = 200,
) -> dict[str, object]:
    headers: dict[str, str] = {}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    if bootstrap_key is not None:
        headers["X-OmniMind-Bootstrap-Key"] = bootstrap_key
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        content_type = "application/json"
    if content_type is not None:
        headers["Content-Type"] = content_type
    url_request = Request(f"{BASE_URL}{path}", data=body, headers=headers, method=method)
    try:
        with urlopen(url_request, timeout=10) as response:
            status = response.status
            response_body = response.read()
    except HTTPError as error:
        status = error.code
        response_body = error.read()
    if status != expected_status:
        detail = response_body.decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"{method} {path} returned HTTP {status}: {detail}")
    if not response_body:
        return {}
    result = json.loads(response_body)
    if not isinstance(result, dict):
        raise RuntimeError(f"{method} {path} returned an unexpected response shape")
    return result


def multipart_file(filename: str, content: bytes) -> tuple[bytes, str]:
    boundary = f"omnimind-smoke-{uuid.uuid4().hex}"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        "Content-Type: text/markdown\r\n\r\n"
    ).encode("ascii")
    body += content + f"\r\n--{boundary}--\r\n".encode("ascii")
    return body, f"multipart/form-data; boundary={boundary}"


def main() -> None:
    bootstrap_key = os.environ["OMNIMIND_BOOTSTRAP_API_KEY"]
    slug = f"ci-smoke-{uuid.uuid4().hex[:16]}"
    owner_key: str | None = None
    test_key: str | None = None
    test_key_id: str | None = None
    document_id: str | None = None

    organization = request(
        "POST",
        "/v1/organizations",
        payload={
            "name": "OmniMind CI Smoke Test",
            "slug": slug,
            "owner_email": f"{slug}@example.test",
            "owner_name": "CI Smoke Test",
        },
        content_type="application/json",
        expected_status=201,
        bootstrap_key=bootstrap_key,
    )
    owner_key = str(organization["api_key"])
    organization_record = cast(dict[str, object], organization["organization"])
    organization_id = str(organization_record["id"])
    print(f"Created isolated organization {organization_id}")

    try:
        workspace = request(
            "POST",
            "/v1/workspaces",
            token=owner_key,
            payload={"name": "CI Smoke Workspace", "slug": "ci-smoke"},
            expected_status=201,
        )
        workspace_id = str(workspace["id"])
        key_result = request(
            "POST",
            "/v1/api-keys",
            token=owner_key,
            payload={
                "name": "CI smoke integration key",
                "workspace_id": workspace_id,
                "scopes": ["knowledge:read", "knowledge:write", "search:read"],
            },
            expected_status=201,
        )
        key_metadata = cast(dict[str, object], key_result["api_key"])
        test_key = str(key_result["secret"])
        test_key_id = str(key_metadata["id"])

        knowledge_base = request(
            "POST",
            "/v1/knowledge-bases",
            token=test_key,
            payload={
                "name": "CI Smoke Knowledge",
                "description": "Temporary full-stack smoke-test data",
                "workspace_id": workspace_id,
            },
            expected_status=201,
        )
        knowledge_base_id = str(knowledge_base["id"])
        file_body, file_type = multipart_file(SAMPLE_PATH.name, SAMPLE_PATH.read_bytes())
        uploaded = request(
            "POST",
            f"/v1/knowledge-bases/{knowledge_base_id}/documents",
            token=test_key,
            body=file_body,
            content_type=file_type,
            expected_status=202,
        )
        document_id = str(uploaded["id"])
        print("Document upload returned HTTP 202")

        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            document = request("GET", f"/v1/documents/{document_id}", token=test_key)
            status = document["status"]
            if status == "completed":
                break
            if status == "failed":
                raise RuntimeError(f"Document ingestion failed: {document.get('error_message')}")
            time.sleep(1)
        else:
            raise TimeoutError("Document ingestion did not complete within 120 seconds")
        print("Worker completed document ingestion")

        search = request(
            "POST",
            "/v1/retrieval/search",
            token=test_key,
            payload={
                "query": "30 calendar days purchase order number",
                "knowledge_base_ids": [knowledge_base_id],
                "limit": 5,
            },
        )
        results = cast(list[dict[str, object]], search.get("results", []))
        matching = [result for result in results if result.get("document_id") == document_id]
        content = str(matching[0].get("content", "")) if matching else ""
        if not matching or "30 calendar days" not in content:
            raise AssertionError("Search did not return the uploaded refund-policy evidence")
        print("Keyword search returned the uploaded document and expected text")
    finally:
        if document_id and test_key:
            try:
                request(
                    "DELETE",
                    f"/v1/documents/{document_id}",
                    token=test_key,
                    expected_status=204,
                )
            except Exception as error:  # noqa: BLE001 - teardown is backed by volume removal.
                print(f"Document API cleanup did not complete: {type(error).__name__}")
        if test_key_id and owner_key:
            try:
                request(
                    "DELETE",
                    f"/v1/api-keys/{test_key_id}",
                    token=owner_key,
                    expected_status=204,
                )
            except Exception as error:  # noqa: BLE001 - teardown is backed by volume removal.
                print(f"API-key cleanup did not complete: {type(error).__name__}")


if __name__ == "__main__":
    main()

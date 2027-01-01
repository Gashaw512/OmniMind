from __future__ import annotations

import importlib.util
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.request import Request

import pytest
from fastapi.testclient import TestClient

import apps.api.routes as routes
from apps.api.main import app
from packages.core.database import get_bootstrap_session
from packages.core.rate_limit import limiter

smoke_spec = importlib.util.spec_from_file_location(
    "omnimind_ci_compose_smoke", Path(__file__).parents[2] / "scripts" / "ci_compose_smoke.py"
)
assert smoke_spec is not None and smoke_spec.loader is not None
ci_compose_smoke = importlib.util.module_from_spec(smoke_spec)
smoke_spec.loader.exec_module(ci_compose_smoke)


class BootstrapResult:
    def __init__(self, row: dict[str, object]) -> None:
        self.row = row

    def mappings(self) -> BootstrapResult:
        return self

    def one(self) -> dict[str, object]:
        return self.row


class BootstrapSession:
    def __init__(self) -> None:
        self.execute_count = 0

    def execute(self, _statement: object, parameters: dict[str, Any]) -> BootstrapResult:
        self.execute_count += 1
        return BootstrapResult(
            {
                "id": parameters["org_id"],
                "name": parameters["org_name"],
                "slug": parameters["slug"],
                "created_at": datetime.now(UTC),
            }
        )

    def commit(self) -> None:
        pass


def bootstrap_client(monkeypatch: pytest.MonkeyPatch) -> tuple[TestClient, BootstrapSession, str]:
    session = BootstrapSession()
    credential = "unit-test-bootstrap-credential-with-over-32-bytes"
    monkeypatch.setattr(routes.settings, "bootstrap_api_key", credential)
    monkeypatch.setattr(
        routes.settings, "api_key_pepper", "unit-test-api-key-pepper-with-at-least-32-bytes"
    )

    async def allow(_subject: str) -> tuple[bool, int]:
        return True, 60

    monkeypatch.setattr(limiter, "allow", allow)
    monkeypatch.setitem(app.dependency_overrides, get_bootstrap_session, lambda: session)
    return TestClient(app), session, credential


def test_valid_bootstrap_credential_is_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    client, session, credential = bootstrap_client(monkeypatch)
    response = client.post(
        "/v1/organizations",
        headers={"X-OmniMind-Bootstrap-Key": credential},
        json={
            "name": "Unit test organization",
            "slug": "unit-test-organization",
            "owner_email": "owner@example.test",
            "owner_name": "Test owner",
        },
    )
    assert response.status_code == 201
    assert session.execute_count == 1


def test_missing_bootstrap_credential_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    client, session, _ = bootstrap_client(monkeypatch)
    response = client.post(
        "/v1/organizations",
        json={
            "name": "Unit test organization",
            "slug": "missing-bootstrap-credential",
            "owner_email": "owner@example.test",
            "owner_name": "Test owner",
        },
    )
    assert response.status_code == 401
    assert session.execute_count == 0


def test_invalid_bootstrap_credential_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    client, session, _ = bootstrap_client(monkeypatch)
    response = client.post(
        "/v1/organizations",
        headers={"X-OmniMind-Bootstrap-Key": "invalid-bootstrap-credential"},
        json={
            "name": "Unit test organization",
            "slug": "invalid-bootstrap-credential",
            "owner_email": "owner@example.test",
            "owner_name": "Test owner",
        },
    )
    assert response.status_code == 401
    assert session.execute_count == 0


def test_smoke_runner_sends_bootstrap_header_not_bearer(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    class Response:
        status = 201

        def __enter__(self) -> Response:
            return self

        def __exit__(self, *_exc: object) -> None:
            return None

        def read(self) -> bytes:
            return b"{}"

    def fake_urlopen(request: Request, timeout: float) -> Response:
        captured["request"] = request
        assert timeout == 10
        return Response()

    monkeypatch.setattr(ci_compose_smoke, "urlopen", fake_urlopen)
    ci_compose_smoke.request(
        "POST",
        "/v1/organizations",
        bootstrap_key="test-only-bootstrap-key",
        payload={"name": "test"},
        expected_status=201,
    )
    sent_request = captured["request"]
    assert isinstance(sent_request, Request)
    headers = {name.lower(): value for name, value in sent_request.header_items()}
    assert headers["x-omnimind-bootstrap-key"] == "test-only-bootstrap-key"
    assert "authorization" not in headers

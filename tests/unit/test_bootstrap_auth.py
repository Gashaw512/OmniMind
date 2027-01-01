from __future__ import annotations

import importlib.util
from pathlib import Path
from urllib.request import Request

import pytest

smoke_spec = importlib.util.spec_from_file_location(
    "omnimind_ci_compose_smoke", Path(__file__).parents[2] / "scripts" / "ci_compose_smoke.py"
)
assert smoke_spec is not None and smoke_spec.loader is not None
ci_compose_smoke = importlib.util.module_from_spec(smoke_spec)
smoke_spec.loader.exec_module(ci_compose_smoke)


def test_smoke_runner_uses_bootstrap_header(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Request] = {}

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

    headers = {name.lower(): value for name, value in captured["request"].header_items()}
    assert headers["x-omnimind-bootstrap-key"] == "test-only-bootstrap-key"
    assert "authorization" not in headers

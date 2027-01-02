from __future__ import annotations

import base64
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

runner_path = Path(__file__).parents[2] / "examples" / "identity-demo" / "run.py"
runner_spec = importlib.util.spec_from_file_location("omnimind_identity_demo", runner_path)
assert runner_spec is not None and runner_spec.loader is not None
identity_demo = importlib.util.module_from_spec(runner_spec)
runner_spec.loader.exec_module(identity_demo)


def test_compose_run_failure_prints_output_status_and_logs(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[list[str]] = []
    responses = [
        subprocess.CompletedProcess([], 1, "compose run output", "Docker run failed"),
        subprocess.CompletedProcess([], 0, "api exited (1); keycloak running", ""),
        subprocess.CompletedProcess([], 0, "api: database connection refused", ""),
    ]

    def fake_run(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        return responses.pop(0)

    monkeypatch.setattr(identity_demo.subprocess, "run", fake_run)

    with pytest.raises(identity_demo.DemoError, match="Docker Compose run failed"):
        identity_demo._compose(Path("demo.env"), "run", "--rm", "migrate", "python")

    output = capsys.readouterr().err
    assert "compose run output" in output
    assert "Docker run failed" in output
    assert "api exited (1); keycloak running" in output
    assert "api: database connection refused" in output
    assert any(command[-2:] == ["ps", "--all"] for command in calls)
    assert any("logs" in command and "keycloak" in command for command in calls)


def test_demo_failure_attempts_project_scoped_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, ...]] = []

    def fake_compose(
        _env_file: Path, *args: str, check: bool = True
    ) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        if args == ("up", "--detach", "--build"):
            raise identity_demo.DemoError("simulated startup failure")
        return subprocess.CompletedProcess([], 0, "", "")

    monkeypatch.setattr(identity_demo, "_check_compose_version", lambda: None)
    monkeypatch.setattr(identity_demo, "_compose", fake_compose)

    class TemporaryDirectory:
        def __init__(self, **_: object) -> None:
            pass

        def __enter__(self) -> str:
            return str(identity_demo.DEMO)

        def __exit__(self, *_: object) -> None:
            return None

    monkeypatch.setattr(identity_demo.tempfile, "TemporaryDirectory", TemporaryDirectory)
    monkeypatch.setattr(identity_demo, "_write_env", lambda *_: None)

    with pytest.raises(identity_demo.DemoError, match="simulated startup failure"):
        identity_demo.up()

    assert calls[-1] == ("down", "--volumes", "--remove-orphans")


def test_search_failure_reports_safe_status_and_document_counts() -> None:
    expected = {"policy-a", "policy-b"}

    error = identity_demo._search_failure("Valid teller search", 200, {"policy-a"}, expected)

    assert str(error) == (
        "Valid teller search expected HTTP 200 and 2 distinct policy documents; "
        "received HTTP 200 and 1 distinct documents (1 missing, 0 unexpected)"
    )


def test_valid_user_search_uses_token_immediately_before_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []

    def issue_token(username: str, _password: str) -> tuple[str, int]:
        events.append(f"token:{username}")
        return f"token-for-{username}", 0

    def search_diagnostic(_api_key: str, token: str | None) -> tuple[int, set[str], dict[str, str]]:
        events.append(f"search:{token}")
        return 200, {"policy-a", "policy-b"}, {}

    monkeypatch.setattr(identity_demo, "_token", issue_token)
    monkeypatch.setattr(identity_demo, "_search_diagnostic", search_diagnostic)

    result = identity_demo._valid_user_search(
        Path("demo.env"),
        "demo-organization",
        "fake-key",
        "teller",
        "fake-password",
        {"policy-a", "policy-b"},
    )

    assert result == ("token-for-teller", 200, {"policy-a", "policy-b"})
    assert events == ["token:teller", "search:token-for-teller"]


def test_search_diagnostic_preserves_request_contract_without_printing_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[object, ...]] = []

    def api(*args: object, **kwargs: object) -> tuple[int, dict[str, object]]:
        calls.append((*args, kwargs))
        return 401, {
            "error": {"code": "http_401", "message": "Invalid user token"},
            "request_id": "request-123",
        }

    monkeypatch.setattr(identity_demo, "_api", api)

    status_code, documents, diagnostic = identity_demo._search_diagnostic(
        "fake-api-key", "fake-user-token"
    )

    assert status_code == 401
    assert documents == set()
    assert diagnostic == {
        "code": "http_401",
        "message": "Invalid user token",
        "request_id": "request-123",
    }
    assert calls[0][0:2] == ("POST", "/v1/retrieval/search")
    assert calls[0][2] == {
        "api_key": "fake-api-key",
        "user_token": "fake-user-token",
        "payload": {"query": identity_demo.SEARCH_QUERY, "limit": 10},
    }


def test_api_uses_expected_url_and_separate_application_and_user_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    def request(method: str, url: str, **kwargs: object) -> tuple[int, dict[str, object]]:
        captured.update(method=method, url=url, **kwargs)
        return 200, {}

    monkeypatch.setattr(identity_demo, "_request", request)

    identity_demo._api(
        "POST",
        "/v1/retrieval/search",
        api_key="fake-api-key",
        user_token="fake-user-token",
        payload={"query": "fake text", "limit": 2},
    )

    assert captured["method"] == "POST"
    assert captured["url"] == f"{identity_demo.API_HOST_URL}/v1/retrieval/search"
    assert captured["headers"] == {
        "Authorization": "Bearer fake-api-key",
        "X-OmniMind-User-Token": "fake-user-token",
        "Content-Type": "application/json",
    }


def test_valid_user_search_includes_audit_reason_on_auth_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(identity_demo, "_token", lambda *_: ("fake-token", 0))
    monkeypatch.setattr(
        identity_demo,
        "_search_diagnostic",
        lambda *_: (
            401,
            set(),
            {"code": "http_401", "message": "Invalid user token", "request_id": "req-1"},
        ),
    )
    monkeypatch.setattr(
        identity_demo,
        "_audit_rows",
        lambda *_: [
            {
                "action": "user_identity.rejected",
                "user_id": None,
                "reason_code": "issuer_not_configured_for_organization",
            }
        ],
    )

    with pytest.raises(identity_demo.DemoError, match="issuer_not_configured_for_organization"):
        identity_demo._valid_user_search(
            Path("demo.env"),
            "org-1",
            "fake-api-key",
            "teller",
            "fake-password",
            {"doc-1"},
        )


def test_demo_realm_uses_custom_audience_for_non_client_api_identifier() -> None:
    realm = json.loads(
        (identity_demo.DEMO / "realm" / "omnimind-demo-realm.json").read_text(encoding="utf-8")
    )
    client = next(item for item in realm["clients"] if item["clientId"] == identity_demo.CLIENT_ID)
    audience_mapper = next(
        item
        for item in client["protocolMappers"]
        if item["protocolMapper"] == "oidc-audience-mapper"
    )

    assert audience_mapper["config"]["included.custom.audience"] == identity_demo.AUDIENCE
    assert "included.client.audience" not in audience_mapper["config"]
    assert identity_demo.AUDIENCE not in {item["clientId"] for item in realm["clients"]}


def test_demo_token_preflight_reports_missing_claim_name_without_claim_values() -> None:
    claims = {
        "iss": identity_demo.ISSUER,
        "sub": identity_demo.TELLER_ID,
        "exp": 1_800_000_000,
        "nbf": 1_700_000_000,
        "azp": identity_demo.CLIENT_ID,
    }
    payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    token = f"header.{payload}.signature"

    with pytest.raises(identity_demo.DemoError, match="missing required claim\\(s\\): aud"):
        identity_demo._token_claims(token)

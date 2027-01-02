from __future__ import annotations

import importlib.util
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

    def search(_api_key: str, token: str | None) -> tuple[int, set[str]]:
        events.append(f"search:{token}")
        return 200, {"policy-a", "policy-b"}

    monkeypatch.setattr(identity_demo, "_token", issue_token)
    monkeypatch.setattr(identity_demo, "_search", search)

    result = identity_demo._valid_user_search(
        "fake-key", "teller", "fake-password", {"policy-a", "policy-b"}
    )

    assert result == ("token-for-teller", 200, {"policy-a", "policy-b"})
    assert events == ["token:teller", "search:token-for-teller"]

from __future__ import annotations

import importlib.util
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

ops_path = Path(__file__).parents[2] / "examples" / "identity-demo" / "ops.py"
ops_spec = importlib.util.spec_from_file_location("omnimind_identity_demo_ops", ops_path)
assert ops_spec is not None and ops_spec.loader is not None
identity_demo_ops = importlib.util.module_from_spec(ops_spec)
ops_spec.loader.exec_module(identity_demo_ops)


def test_seed_users_flushes_users_before_foreign_key_memberships(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    operations: list[str] = []

    class FakeEngine:
        def dispose(self) -> None:
            operations.append("dispose")

    class FakeSession:
        def __init__(self, _: FakeEngine) -> None:
            pass

        def __enter__(self) -> FakeSession:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def begin(self) -> Any:
            return nullcontext()

        def add(self, value: object) -> None:
            operations.append(type(value).__name__)

        def flush(self) -> None:
            operations.append("flush")

    monkeypatch.setattr(
        identity_demo_ops,
        "get_settings",
        lambda: SimpleNamespace(migration_database_url="postgresql://demo"),
    )
    monkeypatch.setattr(identity_demo_ops, "create_engine", lambda *_args, **_kwargs: FakeEngine())
    monkeypatch.setattr(identity_demo_ops, "Session", FakeSession)

    assert identity_demo_ops.main(["seed-users", "--organization-id", str(uuid4())]) == 0
    assert operations == ["User", "User", "flush", "Membership", "Membership", "dispose"]
    assert "teller_user_id" in capsys.readouterr().out

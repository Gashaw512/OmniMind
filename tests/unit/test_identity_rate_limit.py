import importlib
import uuid

from fastapi.testclient import TestClient


def test_user_token_attempts_are_rate_limited_per_api_key_before_database(monkeypatch) -> None:
    api = importlib.import_module("apps.api.main")
    key_id = uuid.uuid4()
    subjects: list[str] = []
    expected_subject = "opaque-credential-bucket"

    monkeypatch.setattr(
        api,
        "identity_rate_limit_subject",
        lambda _key_id, _key_digest: expected_subject,
    )

    async def allow(subject: str) -> tuple[bool, int]:
        subjects.append(subject)
        if subject == f"user_identity:{expected_subject}":
            return False, 17
        return True, 60

    monkeypatch.setattr(api.limiter, "allow", allow)
    monkeypatch.setattr(api, "inspect_key", lambda _token: (key_id, "d" * 64))

    response = TestClient(api.app).get(
        "/v1/organizations",
        headers={
            "Authorization": "Bearer local-test-key",
            "X-OmniMind-User-Token": "unverified-token",
        },
    )

    assert response.status_code == 429
    assert response.headers["Retry-After"] == "17"
    assert subjects == ["testclient", f"user_identity:{expected_subject}"]

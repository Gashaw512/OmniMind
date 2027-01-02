import base64
import json
import time
import uuid
from collections.abc import Callable
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from packages.core.config import Settings
from packages.identity.user_tokens import (
    IdentityTokenError,
    ProviderConfiguration,
    UserTokenVerifier,
)

ISSUER = "https://identity.example.test/realms/omnimind"
AUDIENCE = "omnimind-api"
CLIENT_ID = "bank-web"
JWKS_URL = "https://identity.example.test/realms/omnimind/protocol/openid-connect/certs"
ORGANIZATION_ID = uuid.uuid4()
APPLICATION_ID = uuid.uuid4()


def _b64(value: int) -> str:
    length = max(1, (value.bit_length() + 7) // 8)
    return base64.urlsafe_b64encode(value.to_bytes(length, "big")).rstrip(b"=").decode()


def _key_pair(kid: str = "key-1") -> tuple[Any, dict[str, str]]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_numbers = private_key.public_key().public_numbers()
    jwk = {
        "kty": "RSA",
        "kid": kid,
        "use": "sig",
        "key_ops": ["verify"],
        "alg": "RS256",
        "n": _b64(public_numbers.n),
        "e": _b64(public_numbers.e),
    }
    return private_key, jwk


def _token(
    private_key: Any,
    *,
    kid: str = "key-1",
    issuer: str = ISSUER,
    audience: str = AUDIENCE,
    client_id: str = CLIENT_ID,
    remove_claim: str | None = None,
    overrides: dict[str, Any] | None = None,
    algorithm: str = "RS256",
) -> str:
    now = int(time.time())
    claims: dict[str, Any] = {
        "iss": issuer,
        "sub": "employee-123",
        "aud": audience,
        "exp": now + 120,
        "nbf": now - 2,
        "azp": client_id,
    }
    if remove_claim:
        claims.pop(remove_claim)
    claims.update(overrides or {})
    return jwt.encode(claims, private_key, algorithm=algorithm, headers={"kid": kid})


def _verifier(
    fetch: Callable[[str], dict[str, Any]], *, application_id: uuid.UUID = APPLICATION_ID
) -> UserTokenVerifier:
    provider = ProviderConfiguration(
        organization_id=ORGANIZATION_ID,
        issuer=ISSUER,
        audience=AUDIENCE,
        jwks_url=JWKS_URL,
        clients={CLIENT_ID: application_id},
    )
    return UserTokenVerifier([provider], jwks_fetch=fetch)


def test_verifies_signed_user_token_and_binds_application() -> None:
    private_key, jwk = _key_pair()
    verifier = _verifier(lambda _: {"keys": [jwk]})
    identity = verifier.verify(
        _token(private_key), organization_id=ORGANIZATION_ID, application_id=APPLICATION_ID
    )
    assert (identity.issuer, identity.subject) == (ISSUER, "employee-123")


@pytest.mark.parametrize(
    ("kwargs", "reason"),
    [
        ({"overrides": {"exp": int(time.time()) - 30}}, "token_expired"),
        ({"overrides": {"nbf": int(time.time()) + 60}}, "token_not_yet_valid"),
        ({"audience": "other-api"}, "audience_mismatch"),
        ({"issuer": "https://other.example.test/realm"}, "issuer_not_configured_for_organization"),
        ({"remove_claim": "aud"}, "required_claim_missing"),
        ({"remove_claim": "nbf"}, "required_claim_missing"),
    ],
)
def test_rejects_invalid_required_claims(kwargs: dict[str, Any], reason: str) -> None:
    private_key, jwk = _key_pair()
    verifier = _verifier(lambda _: {"keys": [jwk]})
    token = _token(private_key, **kwargs)
    with pytest.raises(IdentityTokenError) as error:
        verifier.verify(token, organization_id=ORGANIZATION_ID, application_id=APPLICATION_ID)
    assert error.value.reason_code == reason


def test_rejects_forged_signature() -> None:
    trusted_key, trusted_jwk = _key_pair()
    forged_key, _ = _key_pair()
    verifier = _verifier(lambda _: {"keys": [trusted_jwk]})
    token = _token(forged_key)
    with pytest.raises(IdentityTokenError, match="signature_invalid"):
        verifier.verify(token, organization_id=ORGANIZATION_ID, application_id=APPLICATION_ID)
    assert trusted_key is not forged_key


def test_rejects_disallowed_algorithm_without_fetching_jwks() -> None:
    fetches = 0

    def fetch(_: str) -> dict[str, Any]:
        nonlocal fetches
        fetches += 1
        return {"keys": []}

    token = _token("local-secret-value-that-is-long-enough-for-hs256", algorithm="HS256")
    with pytest.raises(IdentityTokenError, match="disallowed_algorithm"):
        _verifier(fetch).verify(
            token, organization_id=ORGANIZATION_ID, application_id=APPLICATION_ID
        )
    assert fetches == 0


def test_rejects_wrong_azp_and_unbound_application_before_jwks_fetch() -> None:
    fetches = 0

    def fetch(_: str) -> dict[str, Any]:
        nonlocal fetches
        fetches += 1
        return {"keys": []}

    private_key, _ = _key_pair()
    verifier = _verifier(fetch)
    token = _token(private_key, client_id="different-client")
    with pytest.raises(IdentityTokenError, match="application_client_binding_failed"):
        verifier.verify(token, organization_id=ORGANIZATION_ID, application_id=APPLICATION_ID)
    with pytest.raises(IdentityTokenError, match="application_client_binding_failed"):
        verifier.verify(token, organization_id=ORGANIZATION_ID, application_id=uuid.uuid4())
    assert fetches == 0


def test_jwks_rotation_and_unknown_kid_fetch_throttle() -> None:
    private_one, jwk_one = _key_pair("key-1")
    private_two, jwk_two = _key_pair("key-2")
    keys = [jwk_one]
    fetches = 0

    def fetch(_: str) -> dict[str, Any]:
        nonlocal fetches
        fetches += 1
        return {"keys": list(keys)}

    verifier = _verifier(fetch)
    verifier.verify(
        _token(private_one), organization_id=ORGANIZATION_ID, application_id=APPLICATION_ID
    )
    keys.append(jwk_two)
    verifier.verify(
        _token(private_two, kid="key-2"),
        organization_id=ORGANIZATION_ID,
        application_id=APPLICATION_ID,
    )
    assert fetches == 2

    with pytest.raises(IdentityTokenError, match="unknown_signing_key"):
        verifier.verify(
            _token(private_two, kid="attacker-kid"),
            organization_id=ORGANIZATION_ID,
            application_id=APPLICATION_ID,
        )
    assert fetches == 2


def test_jwks_failure_denies_when_no_cached_key_exists() -> None:
    private_key, _ = _key_pair()

    def unavailable(_: str) -> dict[str, Any]:
        raise OSError("private transport detail")

    with pytest.raises(IdentityTokenError, match="jwks_unavailable"):
        _verifier(unavailable).verify(
            _token(private_key), organization_id=ORGANIZATION_ID, application_id=APPLICATION_ID
        )


@pytest.mark.parametrize(
    ("environment", "allow_http", "accepted"),
    [("production", False, False), ("development", False, False), ("development", True, True)],
)
def test_http_identity_provider_urls_require_explicit_development_exception(
    environment: str, allow_http: bool, accepted: bool
) -> None:
    provider = {
        "organization_id": str(ORGANIZATION_ID),
        "issuer": "http://keycloak:8080/realms/demo",
        "audience": AUDIENCE,
        "jwks_url": "http://keycloak:8080/realms/demo/protocol/openid-connect/certs",
        "clients": {CLIENT_ID: str(APPLICATION_ID)},
    }
    settings_args: dict[str, Any] = {
        "environment": environment,
        "user_identity_providers": json.dumps([provider]),
        "user_identity_allow_http_in_development": allow_http,
    }
    if environment != "development":
        settings_args.update(
            api_key_pepper="p" * 40,
            bootstrap_api_key="b" * 40,
            bootstrap_database_url="postgresql+psycopg://unused",
            redis_url="redis://localhost:6379/0",
        )
    settings = Settings(**settings_args)
    if accepted:
        assert UserTokenVerifier.from_settings(settings).issuer_configured(
            organization_id=ORGANIZATION_ID, issuer=provider["issuer"]
        )
    else:
        with pytest.raises(ValueError, match="must use HTTPS"):
            UserTokenVerifier.from_settings(settings)

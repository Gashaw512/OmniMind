"""Verification of optional, application-bound end-user access tokens."""

from __future__ import annotations

import json
import threading
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

import jwt
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from packages.core.config import Settings

ALLOWED_SIGNING_ALGORITHMS = ("RS256", "PS256", "ES256")
JWKS_CACHE_SECONDS = 300
UNKNOWN_KID_REFRESH_COOLDOWN_SECONDS = 10
JWKS_REQUEST_TIMEOUT_SECONDS = 3
MAX_JWKS_RESPONSE_BYTES = 1_000_000
MAX_JWKS_KEYS = 256
MAX_TOKEN_BYTES = 16_384


class IdentityTokenError(Exception):
    def __init__(self, reason_code: str) -> None:
        self.reason_code = reason_code
        super().__init__(reason_code)


class ProviderConfiguration(BaseModel):
    model_config = ConfigDict(frozen=True)

    organization_id: UUID
    issuer: str = Field(min_length=1, max_length=500)
    audience: str = Field(min_length=1, max_length=300)
    jwks_url: str = Field(min_length=1, max_length=2000)
    clients: dict[str, UUID]


@dataclass(frozen=True)
class VerifiedIdentity:
    issuer: str
    subject: str


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        return None


class JwksKeyCache:
    """Bounded-time JWKS cache with a provider-wide unknown-kid refresh throttle."""

    def __init__(
        self,
        jwks_url: str,
        fetch: Callable[[str], dict[str, Any]] | None = None,
    ) -> None:
        self._jwks_url = jwks_url
        self._fetch = fetch or _fetch_jwks
        self._lock = threading.Lock()
        self._keys: dict[str, list[dict[str, Any]]] = {}
        self._expires_at = 0.0
        self._last_unknown_refresh = float("-inf")

    def signing_key(self, kid: str, algorithm: str) -> Any:
        now = time.monotonic()
        with self._lock:
            must_refresh = now >= self._expires_at
            if not must_refresh and kid not in self._keys:
                if now - self._last_unknown_refresh < UNKNOWN_KID_REFRESH_COOLDOWN_SECONDS:
                    raise IdentityTokenError("unknown_signing_key")
                self._last_unknown_refresh = now
                must_refresh = True
            if must_refresh:
                try:
                    self._keys = _validate_jwks(self._fetch(self._jwks_url))
                except IdentityTokenError:
                    raise
                except Exception:
                    raise IdentityTokenError("jwks_unavailable") from None
                self._expires_at = now + JWKS_CACHE_SECONDS
            candidates = self._keys.get(kid, [])
            for jwk_data in candidates:
                jwk_algorithm = jwk_data.get("alg")
                if jwk_algorithm is not None and jwk_algorithm != algorithm:
                    continue
                try:
                    return jwt.PyJWK.from_dict(jwk_data, algorithm=algorithm).key
                except (jwt.exceptions.PyJWKError, ValueError, TypeError):
                    continue
            raise IdentityTokenError("unknown_signing_key")


class UserTokenVerifier:
    def __init__(
        self,
        providers: list[ProviderConfiguration],
        *,
        jwks_fetch: Callable[[str], dict[str, Any]] | None = None,
    ) -> None:
        self._providers: dict[tuple[UUID, str], ProviderConfiguration] = {}
        self._key_caches: dict[tuple[UUID, str], JwksKeyCache] = {}
        for provider in providers:
            key = (provider.organization_id, provider.issuer)
            if key in self._providers:
                raise ValueError("Duplicate organization and issuer identity provider")
            if not provider.clients:
                raise ValueError("Identity provider must allow at least one client")
            self._providers[key] = provider
            self._key_caches[key] = JwksKeyCache(provider.jwks_url, jwks_fetch)

    @classmethod
    def from_settings(cls, settings: Settings) -> UserTokenVerifier:
        if not settings.user_identity_providers.strip():
            return cls([])
        try:
            raw_providers = json.loads(settings.user_identity_providers)
            if not isinstance(raw_providers, list) or len(raw_providers) > 64:
                raise ValueError
            providers = [ProviderConfiguration.model_validate(item) for item in raw_providers]
        except (json.JSONDecodeError, ValidationError, ValueError, TypeError):
            raise ValueError("OMNIMIND_USER_IDENTITY_PROVIDERS is invalid") from None

        for provider in providers:
            _validate_provider_urls(
                provider,
                allow_http=(
                    settings.environment == "development"
                    and settings.user_identity_allow_http_in_development
                ),
            )
        return cls(providers)

    def issuer_configured(self, *, organization_id: UUID, issuer: str) -> bool:
        return (organization_id, issuer) in self._providers

    def verify(
        self, token: str, *, organization_id: UUID, application_id: UUID
    ) -> VerifiedIdentity:
        if not token or len(token.encode("utf-8", errors="ignore")) > MAX_TOKEN_BYTES:
            raise IdentityTokenError("malformed_token")
        try:
            header = jwt.get_unverified_header(token)
            unverified = jwt.decode(
                token,
                options={
                    "verify_signature": False,
                    "verify_exp": False,
                    "verify_nbf": False,
                    "verify_iat": False,
                    "verify_aud": False,
                    "verify_iss": False,
                },
            )
        except jwt.exceptions.InvalidTokenError:
            raise IdentityTokenError("malformed_token") from None

        algorithm = header.get("alg")
        if algorithm not in ALLOWED_SIGNING_ALGORITHMS:
            raise IdentityTokenError("disallowed_algorithm")
        kid = header.get("kid")
        if not isinstance(kid, str) or not kid or len(kid) > 256:
            raise IdentityTokenError("missing_signing_key_id")
        issuer = unverified.get("iss")
        if not isinstance(issuer, str):
            raise IdentityTokenError("missing_issuer")
        provider_key = (organization_id, issuer)
        provider = self._providers.get(provider_key)
        if provider is None:
            raise IdentityTokenError("issuer_not_configured_for_organization")
        client_id = unverified.get("azp")
        if not isinstance(client_id, str) or not client_id:
            raise IdentityTokenError("missing_authorized_client")
        if provider.clients.get(client_id) != application_id:
            raise IdentityTokenError("application_client_binding_failed")

        key = self._key_caches[provider_key].signing_key(kid, algorithm)
        try:
            claims = jwt.decode(
                token,
                key,
                algorithms=list(ALLOWED_SIGNING_ALGORITHMS),
                issuer=provider.issuer,
                audience=provider.audience,
                options={
                    "require": ["iss", "sub", "aud", "exp", "nbf", "azp"],
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_nbf": True,
                    "verify_aud": True,
                    "verify_iss": True,
                },
            )
        except jwt.exceptions.ExpiredSignatureError:
            raise IdentityTokenError("token_expired") from None
        except jwt.exceptions.ImmatureSignatureError:
            raise IdentityTokenError("token_not_yet_valid") from None
        except jwt.exceptions.MissingRequiredClaimError:
            raise IdentityTokenError("required_claim_missing") from None
        except jwt.exceptions.InvalidIssuerError:
            raise IdentityTokenError("issuer_mismatch") from None
        except jwt.exceptions.InvalidAudienceError:
            raise IdentityTokenError("audience_mismatch") from None
        except jwt.exceptions.InvalidAlgorithmError:
            raise IdentityTokenError("disallowed_algorithm") from None
        except jwt.exceptions.InvalidSignatureError:
            raise IdentityTokenError("signature_invalid") from None
        except jwt.exceptions.InvalidTokenError:
            raise IdentityTokenError("token_invalid") from None

        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject or len(subject) > 500:
            raise IdentityTokenError("invalid_subject")
        if claims.get("azp") != client_id:
            raise IdentityTokenError("application_client_binding_failed")
        return VerifiedIdentity(issuer=provider.issuer, subject=subject)


def _validate_provider_urls(provider: ProviderConfiguration, *, allow_http: bool) -> None:
    for value in (provider.issuer, provider.jwks_url):
        parsed = urlsplit(value)
        valid_scheme = parsed.scheme == "https" or (allow_http and parsed.scheme == "http")
        if (
            not valid_scheme
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.fragment
        ):
            raise ValueError("Identity issuer and JWKS URL must use HTTPS")
    if not provider.clients or any(not client_id for client_id in provider.clients):
        raise ValueError("Identity provider client bindings are invalid")


def _fetch_jwks(url: str) -> dict[str, Any]:
    request = Request(url, headers={"Accept": "application/json"})
    opener = build_opener(_NoRedirect())
    try:
        with opener.open(request, timeout=JWKS_REQUEST_TIMEOUT_SECONDS) as response:
            data = response.read(MAX_JWKS_RESPONSE_BYTES + 1)
    except (HTTPError, URLError, TimeoutError, OSError):
        raise IdentityTokenError("jwks_unavailable") from None
    if len(data) > MAX_JWKS_RESPONSE_BYTES:
        raise IdentityTokenError("jwks_response_too_large")
    try:
        payload = json.loads(data)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise IdentityTokenError("jwks_invalid") from None
    if not isinstance(payload, dict):
        raise IdentityTokenError("jwks_invalid")
    return payload


def _validate_jwks(payload: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    keys = payload.get("keys")
    if not isinstance(keys, list) or len(keys) > MAX_JWKS_KEYS:
        raise IdentityTokenError("jwks_invalid")
    result: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for key_data in keys:
        if not isinstance(key_data, dict):
            raise IdentityTokenError("jwks_invalid")
        kid = key_data.get("kid")
        if not isinstance(kid, str) or not kid or len(kid) > 256:
            continue
        if key_data.get("use", "sig") != "sig":
            continue
        key_ops = key_data.get("key_ops")
        if key_ops is not None and "verify" not in key_ops:
            continue
        result[kid].append(key_data)
    return dict(result)

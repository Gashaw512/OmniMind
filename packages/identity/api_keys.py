import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime

from packages.core.config import get_settings
from packages.identity.models import ApiKey

ALLOWED_SCOPES = frozenset(
    {
        "organizations:read",
        "workspaces:read",
        "workspaces:write",
        "api_keys:manage",
        "knowledge:read",
        "knowledge:write",
        "search:read",
    }
)


@dataclass(frozen=True)
class KeyMaterial:
    record: ApiKey
    secret: str


def _pepper() -> bytes:
    pepper = get_settings().api_key_pepper.encode()
    if len(pepper) < 32:
        raise RuntimeError("OMNIMIND_API_KEY_PEPPER must contain at least 32 bytes")
    return pepper


def issue_key(
    *,
    organization_id: uuid.UUID,
    name: str,
    scopes: list[str],
    workspace_id: uuid.UUID | None = None,
    application_id: uuid.UUID | None = None,
    expires_at: datetime | None = None,
) -> KeyMaterial:
    key_id = uuid.uuid4()
    secret_part = secrets.token_urlsafe(32)
    raw_secret = f"omni_v1_{key_id.hex}_{secret_part}"
    prefix = f"omni_v1_{key_id.hex[:16]}"
    digest = hmac.new(_pepper(), secret_part.encode(), hashlib.sha256).hexdigest()
    return KeyMaterial(
        record=ApiKey(
            id=key_id,
            application_id=application_id or key_id,
            organization_id=organization_id,
            workspace_id=workspace_id,
            name=name,
            key_prefix=prefix,
            key_digest=digest,
            scopes=scopes,
            expires_at=expires_at,
        ),
        secret=raw_secret,
    )


def inspect_key(raw_key: str) -> tuple[uuid.UUID, str] | None:
    parts = raw_key.split("_", maxsplit=3)
    if len(parts) != 4 or parts[0:2] != ["omni", "v1"]:
        return None
    try:
        key_id = uuid.UUID(hex=parts[2])
    except ValueError:
        return None
    secret_part = parts[3]
    if len(secret_part) < 40:
        return None
    return key_id, hmac.new(_pepper(), secret_part.encode(), hashlib.sha256).hexdigest()


def identity_rate_limit_subject(key_id: uuid.UUID, key_digest: str) -> str:
    """Return a non-reversible limiter key bound to the complete API credential."""
    value = b"omnimind:user-identity-rate-limit:" + key_id.bytes + bytes.fromhex(key_digest)
    return hmac.new(_pepper(), value, hashlib.sha256).hexdigest()

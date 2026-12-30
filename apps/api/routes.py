import json
import secrets
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from packages.core.config import get_settings
from packages.core.database import bind_api_key, clear_tenant, get_bootstrap_session, get_session
from packages.core.rate_limit import limiter
from packages.identity.api_keys import ALLOWED_SCOPES, inspect_key, issue_key
from packages.identity.models import ApiKey, AuditEvent, Organization, Workspace
from packages.identity.schemas import (
    ApiKeyCreate,
    ApiKeyCreated,
    ApiKeyRead,
    ApiKeySecretCreated,
    OrganizationCreate,
    OrganizationRead,
    Principal,
    WorkspaceCreate,
    WorkspaceRead,
)

router = APIRouter()
settings = get_settings()
OWNER_SCOPES = sorted(ALLOWED_SCOPES)


def _unauthorized() -> HTTPException:
    return HTTPException(status_code=401, detail="Invalid or inactive API key")


def _tenant_session_with_db(
    authorization: str | None = Header(default=None),
    session: Session = Depends(get_session),
) -> Generator[tuple[Principal, Session], None, None]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer API key required")
    material = inspect_key(authorization.removeprefix("Bearer ").strip())
    if material is None:
        raise _unauthorized()
    key_id, digest = material
    row = (
        session.execute(
            text(
                "SELECT organization_id, api_key_id, workspace_id, scopes "
                "FROM public.omnimind_authenticate_api_key(:key_id, :key_digest)"
            ),
            {"key_id": key_id, "key_digest": digest},
        )
        .mappings()
        .first()
    )
    if row is None:
        raise _unauthorized()
    principal = Principal(
        organization_id=row["organization_id"],
        api_key_id=row["api_key_id"],
        workspace_id=row["workspace_id"],
        scopes=frozenset(row["scopes"]),
    )
    bind_api_key(session, key_id, digest)
    # The auth function updates last_used_at; commit it before application work starts.
    session.commit()
    try:
        yield principal, session
    finally:
        clear_tenant(session)


def _require_scope(principal: Principal, scope: str) -> None:
    if scope not in principal.scopes:
        raise HTTPException(status_code=403, detail="API key lacks the required scope")


def _key_read(record: ApiKey) -> ApiKeyRead:
    return ApiKeyRead(
        id=record.id,
        key_prefix=record.key_prefix,
        name=record.name,
        scopes=record.scopes,
        workspace_id=record.workspace_id,
        expires_at=record.expires_at,
        revoked_at=record.revoked_at,
        last_used_at=record.last_used_at,
        created_at=record.created_at,
    )


@router.get("/organizations", response_model=list[OrganizationRead])
def list_organizations(
    context: tuple[Principal, Session] = Depends(_tenant_session_with_db),
) -> list[OrganizationRead]:
    principal, session = context
    _require_scope(principal, "organizations:read")
    organization = session.get(Organization, principal.organization_id)
    return [OrganizationRead.model_validate(organization)] if organization else []


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
async def ready(session: Session = Depends(get_session)) -> dict[str, str]:
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database unavailable") from None
    if not await limiter.ready():
        raise HTTPException(status_code=503, detail="Rate limit backend unavailable")
    return {"status": "ready"}


@router.post("/organizations", response_model=ApiKeyCreated, status_code=201)
def create_organization(
    payload: OrganizationCreate,
    x_omnimind_bootstrap_key: str | None = Header(default=None),
    session: Session = Depends(get_bootstrap_session),
) -> ApiKeyCreated:
    if not settings.bootstrap_api_key or not secrets.compare_digest(
        x_omnimind_bootstrap_key or "", settings.bootstrap_api_key
    ):
        raise HTTPException(status_code=401, detail="Valid bootstrap credential required")
    organization_id = uuid4()
    user_id = uuid4()
    material = issue_key(
        organization_id=organization_id,
        name="Initial owner key",
        scopes=OWNER_SCOPES,
        expires_at=datetime.now(UTC) + timedelta(days=90),
    )
    row = (
        session.execute(
            text(
                "SELECT id, name, slug, created_at FROM public.omnimind_bootstrap_organization("
                ":org_id, :org_name, :slug, :user_id, :email, :display_name, "
                ":key_id, :key_prefix, :key_digest, CAST(:scopes AS jsonb), :expires_at)"
            ),
            {
                "org_id": organization_id,
                "org_name": payload.name,
                "slug": payload.slug,
                "user_id": user_id,
                "email": payload.owner_email.lower(),
                "display_name": payload.owner_name,
                "key_id": material.record.id,
                "key_prefix": material.record.key_prefix,
                "key_digest": material.record.key_digest,
                "scopes": json.dumps(material.record.scopes),
                "expires_at": material.record.expires_at,
            },
        )
        .mappings()
        .one()
    )
    session.commit()
    organization_read = OrganizationRead(
        id=row["id"], name=row["name"], slug=row["slug"], created_at=row["created_at"]
    )
    return ApiKeyCreated(organization=organization_read, api_key=material.secret)


@router.get("/organizations/{organization_id}", response_model=OrganizationRead)
def get_organization(
    organization_id: UUID,
    context: tuple[Principal, Session] = Depends(_tenant_session_with_db),
) -> OrganizationRead:
    principal, session = context
    _require_scope(principal, "organizations:read")
    if organization_id != principal.organization_id:
        raise HTTPException(status_code=404, detail="Organization not found")
    organization = session.get(Organization, principal.organization_id)
    if organization is None:
        raise HTTPException(status_code=404, detail="Organization not found")
    return OrganizationRead.model_validate(organization)


@router.post("/workspaces", response_model=WorkspaceRead, status_code=201)
def create_workspace(
    payload: WorkspaceCreate,
    context: tuple[Principal, Session] = Depends(_tenant_session_with_db),
) -> WorkspaceRead:
    principal, session = context
    _require_scope(principal, "workspaces:write")
    if principal.workspace_id is not None:
        raise HTTPException(
            status_code=403, detail="Workspace-scoped keys cannot create workspaces"
        )
    workspace = Workspace(
        organization_id=principal.organization_id, name=payload.name, slug=payload.slug
    )
    session.add(workspace)
    session.commit()
    session.refresh(workspace)
    return WorkspaceRead.model_validate(workspace)


@router.get("/workspaces", response_model=list[WorkspaceRead])
def list_workspaces(
    context: tuple[Principal, Session] = Depends(_tenant_session_with_db),
) -> list[WorkspaceRead]:
    principal, session = context
    _require_scope(principal, "workspaces:read")
    query = select(Workspace).where(Workspace.organization_id == principal.organization_id)
    if principal.workspace_id is not None:
        query = query.where(Workspace.id == principal.workspace_id)
    rows = session.scalars(query).all()
    return [WorkspaceRead.model_validate(row) for row in rows]


@router.get("/workspaces/{workspace_id}", response_model=WorkspaceRead)
def get_workspace(
    workspace_id: UUID,
    context: tuple[Principal, Session] = Depends(_tenant_session_with_db),
) -> WorkspaceRead:
    principal, session = context
    _require_scope(principal, "workspaces:read")
    if principal.workspace_id is not None and principal.workspace_id != workspace_id:
        raise HTTPException(status_code=404, detail="Workspace not found")
    workspace = session.scalar(
        select(Workspace).where(
            Workspace.id == workspace_id,
            Workspace.organization_id == principal.organization_id,
        )
    )
    if workspace is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")
    return WorkspaceRead.model_validate(workspace)


@router.post("/api-keys", response_model=ApiKeySecretCreated, status_code=201)
def create_api_key(
    payload: ApiKeyCreate,
    context: tuple[Principal, Session] = Depends(_tenant_session_with_db),
) -> ApiKeySecretCreated:
    principal, session = context
    _require_scope(principal, "api_keys:manage")
    requested_scopes = set(payload.scopes)
    if not requested_scopes or not requested_scopes <= ALLOWED_SCOPES:
        raise HTTPException(status_code=422, detail="One or more API key scopes are invalid")
    if not requested_scopes <= principal.scopes:
        raise HTTPException(status_code=403, detail="API keys cannot grant scopes the caller lacks")
    if principal.workspace_id is not None and payload.workspace_id != principal.workspace_id:
        raise HTTPException(
            status_code=403, detail="API keys cannot exceed the caller workspace scope"
        )
    if payload.workspace_id is not None:
        workspace = session.scalar(
            select(Workspace).where(
                Workspace.id == payload.workspace_id,
                Workspace.organization_id == principal.organization_id,
            )
        )
        if workspace is None:
            raise HTTPException(status_code=404, detail="Workspace not found")
    expires_at = datetime.now(UTC) + timedelta(days=payload.expires_in_days)
    material = issue_key(
        organization_id=principal.organization_id,
        name=payload.name,
        scopes=sorted(requested_scopes),
        workspace_id=payload.workspace_id,
        expires_at=expires_at,
    )
    session.add(material.record)
    session.add(
        AuditEvent(
            organization_id=principal.organization_id,
            workspace_id=material.record.workspace_id,
            actor_api_key_id=principal.api_key_id,
            action="api_key.created",
            resource_type="api_key",
            resource_id=material.record.id,
            details={"key_prefix": material.record.key_prefix, "scopes": material.record.scopes},
        )
    )
    session.commit()
    return ApiKeySecretCreated(api_key=_key_read(material.record), secret=material.secret)


@router.get("/api-keys", response_model=list[ApiKeyRead])
def list_api_keys(
    context: tuple[Principal, Session] = Depends(_tenant_session_with_db),
) -> list[ApiKeyRead]:
    principal, session = context
    _require_scope(principal, "api_keys:manage")
    rows = session.scalars(
        select(ApiKey).where(
            ApiKey.organization_id == principal.organization_id,
            *([ApiKey.workspace_id == principal.workspace_id] if principal.workspace_id else []),
        )
    ).all()
    return [_key_read(row) for row in rows]


@router.post("/api-keys/{api_key_id}/rotate", response_model=ApiKeySecretCreated)
def rotate_api_key(
    api_key_id: UUID,
    context: tuple[Principal, Session] = Depends(_tenant_session_with_db),
) -> ApiKeySecretCreated:
    principal, session = context
    _require_scope(principal, "api_keys:manage")
    old_key = session.scalar(
        select(ApiKey).where(
            ApiKey.id == api_key_id,
            ApiKey.organization_id == principal.organization_id,
            *([ApiKey.workspace_id == principal.workspace_id] if principal.workspace_id else []),
        )
    )
    if old_key is None or old_key.revoked_at is not None:
        raise HTTPException(status_code=404, detail="API key not found")
    now = datetime.now(UTC)
    old_key.revoked_at = now
    material = issue_key(
        organization_id=principal.organization_id,
        name=old_key.name,
        scopes=old_key.scopes,
        workspace_id=old_key.workspace_id,
        expires_at=old_key.expires_at,
    )
    session.add(material.record)
    session.add(
        AuditEvent(
            organization_id=principal.organization_id,
            workspace_id=old_key.workspace_id,
            actor_api_key_id=principal.api_key_id,
            action="api_key.rotated",
            resource_type="api_key",
            resource_id=api_key_id,
            details={"replacement_api_key_id": str(material.record.id)},
        )
    )
    session.commit()
    return ApiKeySecretCreated(api_key=_key_read(material.record), secret=material.secret)


@router.delete("/api-keys/{api_key_id}", status_code=204)
def revoke_api_key(
    api_key_id: UUID,
    context: tuple[Principal, Session] = Depends(_tenant_session_with_db),
) -> None:
    principal, session = context
    _require_scope(principal, "api_keys:manage")
    api_key = session.scalar(
        select(ApiKey).where(
            ApiKey.id == api_key_id,
            ApiKey.organization_id == principal.organization_id,
            *([ApiKey.workspace_id == principal.workspace_id] if principal.workspace_id else []),
        )
    )
    if api_key is None:
        raise HTTPException(status_code=404, detail="API key not found")
    if api_key.revoked_at is None:
        api_key.revoked_at = datetime.now(UTC)
        session.add(
            AuditEvent(
                organization_id=principal.organization_id,
                workspace_id=api_key.workspace_id,
                actor_api_key_id=principal.api_key_id,
                action="api_key.revoked",
                resource_type="api_key",
                resource_id=api_key.id,
                details={"key_prefix": api_key.key_prefix},
            )
        )
        session.commit()

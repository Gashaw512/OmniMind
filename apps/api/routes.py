import hashlib
import secrets
from collections.abc import Generator
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from packages.core.config import get_settings
from packages.core.database import bind_tenant, get_session
from packages.identity.models import ApiKey, Membership, Organization, User, Workspace
from packages.identity.schemas import (
    ApiKeyCreated,
    OrganizationCreate,
    OrganizationRead,
    WorkspaceCreate,
    WorkspaceRead,
)

router = APIRouter()
settings = get_settings()


def _hash_key(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _tenant_session(
    authorization: str | None = Header(default=None),
    session: Session = Depends(get_session),
) -> Generator[tuple[Session, UUID], None, None]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer API key required")
    secret = authorization.removeprefix("Bearer ").strip()
    api_key = session.scalar(
        select(ApiKey).where(ApiKey.key_hash == _hash_key(secret), ApiKey.revoked_at.is_(None))
    )
    if api_key is None:
        raise HTTPException(status_code=401, detail="Invalid API key")
    bind_tenant(session, api_key.organization_id)
    yield session, api_key.organization_id


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
def ready(session: Session = Depends(get_session)) -> dict[str, str]:
    session.execute(select(1))
    return {"status": "ready"}


@router.post("/organizations", response_model=ApiKeyCreated, status_code=201)
def create_organization(
    payload: OrganizationCreate,
    x_omnimind_bootstrap_key: str | None = Header(default=None),
    session: Session = Depends(get_session),
) -> ApiKeyCreated:
    if not settings.bootstrap_api_key or not secrets.compare_digest(
        x_omnimind_bootstrap_key or "", settings.bootstrap_api_key
    ):
        raise HTTPException(status_code=401, detail="Valid bootstrap credential required")
    organization = Organization(name=payload.name, slug=payload.slug)
    user = session.scalar(select(User).where(User.email == payload.owner_email.lower()))
    if user is None:
        user = User(email=payload.owner_email.lower(), display_name=payload.owner_name)
        session.add(user)
        session.flush()
    session.add(organization)
    # Set the policy context before INSERT ... RETURNING, which also needs to
    # satisfy the organization's SELECT policy under PostgreSQL RLS.
    bind_tenant(session, organization.id)
    session.flush()
    session.add(Membership(organization_id=organization.id, user_id=user.id, role="owner"))
    raw_key = f"omni_{secrets.token_urlsafe(32)}"
    session.add(
        ApiKey(
            organization_id=organization.id, name="Initial owner key", key_hash=_hash_key(raw_key)
        )
    )
    session.commit()
    return ApiKeyCreated(
        organization=OrganizationRead.model_validate(organization), api_key=raw_key
    )


@router.get("/organizations", response_model=list[OrganizationRead])
def list_organizations(
    context: tuple[Session, UUID] = Depends(_tenant_session),
) -> list[OrganizationRead]:
    session, organization_id = context
    organization = session.get(Organization, organization_id)
    return [OrganizationRead.model_validate(organization)] if organization else []


@router.get("/organizations/{organization_id}", response_model=OrganizationRead)
def get_organization(
    organization_id: UUID, context: tuple[Session, UUID] = Depends(_tenant_session)
) -> OrganizationRead:
    session, active_organization_id = context
    if organization_id != active_organization_id:
        raise HTTPException(status_code=404, detail="Organization not found")
    organization = session.get(Organization, active_organization_id)
    if organization is None:
        raise HTTPException(status_code=404, detail="Organization not found")
    return OrganizationRead.model_validate(organization)


@router.post("/workspaces", response_model=WorkspaceRead, status_code=201)
def create_workspace(
    payload: WorkspaceCreate, context: tuple[Session, UUID] = Depends(_tenant_session)
) -> WorkspaceRead:
    session, organization_id = context
    workspace = Workspace(organization_id=organization_id, name=payload.name, slug=payload.slug)
    session.add(workspace)
    session.commit()
    session.refresh(workspace)
    return WorkspaceRead.model_validate(workspace)


@router.get("/workspaces", response_model=list[WorkspaceRead])
def list_workspaces(
    context: tuple[Session, UUID] = Depends(_tenant_session),
) -> list[WorkspaceRead]:
    session, organization_id = context
    rows = session.scalars(
        select(Workspace).where(Workspace.organization_id == organization_id)
    ).all()
    return [WorkspaceRead.model_validate(row) for row in rows]


@router.get("/workspaces/{workspace_id}", response_model=WorkspaceRead)
def get_workspace(
    workspace_id: UUID, context: tuple[Session, UUID] = Depends(_tenant_session)
) -> WorkspaceRead:
    session, organization_id = context
    workspace = session.scalar(
        select(Workspace).where(
            Workspace.id == workspace_id, Workspace.organization_id == organization_id
        )
    )
    if workspace is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")
    return WorkspaceRead.model_validate(workspace)

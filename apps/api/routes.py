import hashlib
import json
import secrets
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from pathlib import PurePath
from typing import cast
from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Header,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from packages.core.config import get_settings
from packages.core.database import (
    bind_api_key,
    clear_tenant,
    get_bootstrap_session,
    get_session,
)
from packages.core.rate_limit import limiter
from packages.identity.api_keys import ALLOWED_SCOPES, inspect_key, issue_key
from packages.identity.models import (
    ApiKey,
    AuditEvent,
    Document,
    DocumentChunk,
    DocumentVersion,
    ExternalUserIdentity,
    IngestionJob,
    KnowledgeBase,
    Membership,
    Organization,
    User,
    Workspace,
)
from packages.identity.schemas import (
    ApiKeyCreate,
    ApiKeyCreated,
    ApiKeyRead,
    ApiKeySecretCreated,
    DocumentRead,
    DocumentVersionRead,
    KnowledgeBaseCreate,
    KnowledgeBaseRead,
    OrganizationCreate,
    OrganizationRead,
    Principal,
    SearchRequest,
    SearchResponse,
    SearchResult,
    WorkspaceCreate,
    WorkspaceRead,
)
from packages.identity.user_tokens import IdentityTokenError
from packages.knowledge.ingestion import (
    SUPPORTED_EXTENSIONS,
)
from packages.knowledge.storage import LocalObjectStore

router = APIRouter()
settings = get_settings()
OWNER_SCOPES = sorted(ALLOWED_SCOPES)
object_store = LocalObjectStore()


def _unauthorized() -> HTTPException:
    return HTTPException(status_code=401, detail="Invalid or inactive API key")


def _tenant_session_with_db(
    request: Request,
    authorization: str | None = Header(default=None),
    x_omnimind_user_token: str | None = Header(default=None),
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
                "SELECT organization_id, api_key_id, application_id, workspace_id, scopes "
                "FROM public.omnimind_authenticate_api_key(:key_id, :key_digest)"
            ),
            {"key_id": key_id, "key_digest": digest},
        )
        .mappings()
        .first()
    )
    if row is None:
        raise _unauthorized()
    bind_api_key(session, key_id, digest)
    # The auth function updates last_used_at; commit it before application work starts.
    session.commit()
    user_id: UUID | None = None
    if x_omnimind_user_token is not None:
        verifier = request.app.state.user_token_verifier
        try:
            external_identity = verifier.verify(
                x_omnimind_user_token,
                organization_id=row["organization_id"],
                application_id=row["application_id"],
            )
        except IdentityTokenError as exc:
            _record_identity_check(
                session,
                organization_id=row["organization_id"],
                api_key_id=row["api_key_id"],
                user_id=None,
                accepted=False,
                reason_code=exc.reason_code,
            )
            raise HTTPException(status_code=401, detail="Invalid user token") from None

        identity = session.scalar(
            select(ExternalUserIdentity).where(
                ExternalUserIdentity.organization_id == row["organization_id"],
                ExternalUserIdentity.issuer == external_identity.issuer,
                ExternalUserIdentity.subject == external_identity.subject,
            )
        )
        user = session.get(User, identity.user_id) if identity is not None else None
        if identity is None:
            reason_code = "user_not_linked"
        elif user is None or not user.is_active:
            user_id = identity.user_id
            reason_code = "user_inactive"
        elif (
            session.scalar(
                select(Membership.id).where(
                    Membership.organization_id == row["organization_id"],
                    Membership.user_id == identity.user_id,
                )
            )
            is None
        ):
            user_id = identity.user_id
            reason_code = "membership_missing"
        else:
            user_id = identity.user_id
            reason_code = "verified"

        accepted = reason_code == "verified"
        _record_identity_check(
            session,
            organization_id=row["organization_id"],
            api_key_id=row["api_key_id"],
            user_id=user_id,
            accepted=accepted,
            reason_code=reason_code,
        )
        if not accepted:
            raise HTTPException(status_code=401, detail="Invalid user token")
    try:
        principal = Principal(
            organization_id=row["organization_id"],
            api_key_id=row["api_key_id"],
            application_id=row["application_id"],
            workspace_id=row["workspace_id"],
            scopes=frozenset(row["scopes"]),
            user_id=user_id,
        )
        yield principal, session
    finally:
        clear_tenant(session)


def _record_identity_check(
    session: Session,
    *,
    organization_id: UUID,
    api_key_id: UUID,
    user_id: UUID | None,
    accepted: bool,
    reason_code: str,
) -> None:
    session.add(
        AuditEvent(
            organization_id=organization_id,
            actor_api_key_id=api_key_id,
            actor_user_id=user_id,
            action="user_identity.accepted" if accepted else "user_identity.rejected",
            resource_type="application_key",
            resource_id=api_key_id,
            details={"reason_code": reason_code},
        )
    )
    session.commit()


def _require_scope(principal: Principal, scope: str) -> None:
    if scope not in principal.scopes:
        raise HTTPException(status_code=403, detail="API key lacks the required scope")


def _key_read(record: ApiKey) -> ApiKeyRead:
    return ApiKeyRead(
        id=record.id,
        application_id=record.application_id,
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
    return ApiKeyCreated(
        organization=organization_read,
        api_key=material.secret,
        application_id=material.record.application_id,
    )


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


@router.post("/knowledge-bases", response_model=KnowledgeBaseRead, status_code=201)
def create_knowledge_base(
    payload: KnowledgeBaseCreate,
    context: tuple[Principal, Session] = Depends(_tenant_session_with_db),
) -> KnowledgeBaseRead:
    principal, session = context
    _require_scope(principal, "knowledge:write")
    if principal.workspace_id is not None and payload.workspace_id != principal.workspace_id:
        raise HTTPException(
            status_code=403, detail="Knowledge base is outside the API key workspace"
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
    knowledge_base = KnowledgeBase(
        organization_id=principal.organization_id,
        workspace_id=payload.workspace_id,
        name=payload.name,
        description=payload.description,
    )
    session.add(knowledge_base)
    session.flush()
    session.add(
        AuditEvent(
            organization_id=principal.organization_id,
            workspace_id=knowledge_base.workspace_id,
            actor_api_key_id=principal.api_key_id,
            action="knowledge_base.created",
            resource_type="knowledge_base",
            resource_id=knowledge_base.id,
            details={},
        )
    )
    session.commit()
    session.refresh(knowledge_base)
    return KnowledgeBaseRead.model_validate(knowledge_base)


@router.get("/knowledge-bases", response_model=list[KnowledgeBaseRead])
def list_knowledge_bases(
    context: tuple[Principal, Session] = Depends(_tenant_session_with_db),
) -> list[KnowledgeBaseRead]:
    principal, session = context
    _require_scope(principal, "knowledge:read")
    query = select(KnowledgeBase).where(KnowledgeBase.organization_id == principal.organization_id)
    if principal.workspace_id is not None:
        query = query.where(KnowledgeBase.workspace_id == principal.workspace_id)
    return [
        KnowledgeBaseRead.model_validate(row)
        for row in session.scalars(query.order_by(KnowledgeBase.created_at.desc()))
    ]


@router.post(
    "/knowledge-bases/{knowledge_base_id}/documents",
    response_model=DocumentRead,
    status_code=202,
)
async def upload_document(
    knowledge_base_id: UUID,
    file: UploadFile = File(...),
    document_id: UUID | None = Form(default=None),
    context: tuple[Principal, Session] = Depends(_tenant_session_with_db),
) -> DocumentRead:
    principal, session = context
    _require_scope(principal, "knowledge:write")
    knowledge_base = session.scalar(
        select(KnowledgeBase).where(
            KnowledgeBase.id == knowledge_base_id,
            KnowledgeBase.organization_id == principal.organization_id,
        )
    )
    if knowledge_base is None:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    if principal.workspace_id is not None and knowledge_base.workspace_id != principal.workspace_id:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    filename = PurePath(file.filename or "").name
    suffix = PurePath(filename).suffix.lower()
    if not filename or len(filename) > 255 or suffix not in SUPPORTED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Unsupported document type")
    max_bytes = settings.max_upload_bytes
    chunks: list[bytes] = []
    total = 0
    while block := await file.read(min(1024 * 1024, max_bytes + 1 - total)):
        total += len(block)
        if total > max_bytes:
            raise HTTPException(
                status_code=413, detail="Document exceeds the configured upload limit"
            )
        chunks.append(block)
    data = b"".join(chunks)
    if not data:
        raise HTTPException(status_code=422, detail="Document is empty")
    if suffix == ".pdf" and not data.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="File content does not match PDF type")
    if suffix in {".docx", ".xlsx"} and not data.startswith(b"PK"):
        raise HTTPException(
            status_code=415, detail="File content does not match Office document type"
        )
    checksum = hashlib.sha256(data).hexdigest()
    document = None
    if document_id is not None:
        document = session.scalar(
            select(Document).where(
                Document.id == document_id,
                Document.organization_id == principal.organization_id,
                Document.knowledge_base_id == knowledge_base_id,
            )
        )
        if document is None:
            raise HTTPException(status_code=404, detail="Document not found")
        if document.checksum == checksum:
            return DocumentRead.model_validate(document)
        duplicate = session.scalar(
            select(Document.id).where(
                Document.knowledge_base_id == knowledge_base_id,
                Document.checksum == checksum,
                Document.id != document.id,
            )
        )
        if duplicate is not None:
            raise HTTPException(
                status_code=409, detail="Identical content already exists as another document"
            )
        version_number = (
            int(
                session.scalar(
                    select(func.coalesce(func.max(DocumentVersion.version_number), 0)).where(
                        DocumentVersion.document_id == document.id
                    )
                )
                or 0
            )
            + 1
        )
    else:
        document = session.scalar(
            select(Document).where(
                Document.knowledge_base_id == knowledge_base_id,
                Document.checksum == checksum,
            )
        )
        if document is not None:
            return DocumentRead.model_validate(document)
        version_number = 1
        document_id = uuid4()
    version_id = uuid4()
    object_key = object_store.put(principal.organization_id, version_id, data)
    suffix_mime = {
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".csv": "text/csv",
        ".txt": "text/plain",
        ".md": "text/markdown",
        ".markdown": "text/markdown",
    }
    if document is None:
        document = Document(
            id=document_id,
            organization_id=principal.organization_id,
            knowledge_base_id=knowledge_base_id,
            filename=filename,
            content_type=suffix_mime[suffix],
            checksum=checksum,
            object_key=object_key,
            status="queued",
        )
        session.add(document)
    else:
        document.filename = filename
        document.content_type = suffix_mime[suffix]
        document.checksum = checksum
        document.object_key = object_key
        document.status = "queued"
        document.error_message = None
    version = DocumentVersion(
        id=version_id,
        organization_id=principal.organization_id,
        document_id=document.id,
        version_number=version_number,
        filename=filename,
        content_type=suffix_mime[suffix],
        checksum=checksum,
        object_key=object_key,
        status="queued",
        processing_generation=1,
    )
    session.add(version)
    session.add(
        IngestionJob(
            organization_id=principal.organization_id,
            document_id=document.id,
            document_version_id=version.id,
            generation=version.processing_generation,
            state="queued",
            max_attempts=settings.ingestion_max_attempts,
        )
    )
    session.add(
        AuditEvent(
            organization_id=principal.organization_id,
            workspace_id=knowledge_base.workspace_id,
            actor_api_key_id=principal.api_key_id,
            action="document.uploaded",
            resource_type="document",
            resource_id=document.id,
            details={"filename": filename, "checksum": checksum, "version": version_number},
        )
    )
    try:
        session.commit()
    except Exception:
        session.rollback()
        object_store.delete(object_key)
        raise
    session.refresh(document)
    return DocumentRead.model_validate(document)


@router.get("/knowledge-bases/{knowledge_base_id}/documents", response_model=list[DocumentRead])
def list_documents(
    knowledge_base_id: UUID,
    context: tuple[Principal, Session] = Depends(_tenant_session_with_db),
) -> list[DocumentRead]:
    principal, session = context
    _require_scope(principal, "knowledge:read")
    rows = session.scalars(
        select(Document)
        .join(KnowledgeBase, KnowledgeBase.id == Document.knowledge_base_id)
        .where(
            Document.knowledge_base_id == knowledge_base_id,
            Document.organization_id == principal.organization_id,
            *(
                [KnowledgeBase.workspace_id == principal.workspace_id]
                if principal.workspace_id
                else []
            ),
        )
        .order_by(Document.created_at.desc())
    )
    return [DocumentRead.model_validate(row) for row in rows]


@router.get("/documents/{document_id}", response_model=DocumentRead)
def get_document(
    document_id: UUID,
    context: tuple[Principal, Session] = Depends(_tenant_session_with_db),
) -> DocumentRead:
    principal, session = context
    _require_scope(principal, "knowledge:read")
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return DocumentRead.model_validate(document)


@router.get("/documents/{document_id}/versions", response_model=list[DocumentVersionRead])
def list_document_versions(
    document_id: UUID,
    context: tuple[Principal, Session] = Depends(_tenant_session_with_db),
) -> list[DocumentVersionRead]:
    principal, session = context
    _require_scope(principal, "knowledge:read")
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    versions = session.scalars(
        select(DocumentVersion)
        .where(DocumentVersion.document_id == document.id)
        .order_by(DocumentVersion.version_number.desc())
    ).all()
    return [DocumentVersionRead.model_validate(version) for version in versions]


@router.post("/documents/{document_id}/reindex", response_model=DocumentRead, status_code=202)
def reindex_document(
    document_id: UUID,
    context: tuple[Principal, Session] = Depends(_tenant_session_with_db),
) -> DocumentRead:
    principal, session = context
    _require_scope(principal, "knowledge:write")
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    version = session.scalar(
        select(DocumentVersion)
        .where(DocumentVersion.document_id == document.id)
        .order_by(DocumentVersion.version_number.desc())
        .limit(1)
    )
    if version is None:
        raise HTTPException(status_code=409, detail="Document has no stored version")
    version.processing_generation += 1
    version.status = "queued"
    version.error_message = None
    document.status = "queued"
    document.error_message = None
    session.add(
        IngestionJob(
            organization_id=principal.organization_id,
            document_id=document.id,
            document_version_id=version.id,
            generation=version.processing_generation,
            state="queued",
            max_attempts=settings.ingestion_max_attempts,
        )
    )
    session.add(
        AuditEvent(
            organization_id=principal.organization_id,
            workspace_id=session.scalar(
                select(KnowledgeBase.workspace_id).where(
                    KnowledgeBase.id == document.knowledge_base_id
                )
            ),
            actor_api_key_id=principal.api_key_id,
            action="document.reindex_requested",
            resource_type="document",
            resource_id=document.id,
            details={},
        )
    )
    session.commit()
    session.refresh(document)
    return DocumentRead.model_validate(document)


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(
    document_id: UUID,
    context: tuple[Principal, Session] = Depends(_tenant_session_with_db),
) -> None:
    principal, session = context
    _require_scope(principal, "knowledge:write")
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    object_keys = session.scalars(
        select(DocumentVersion.object_key).where(DocumentVersion.document_id == document.id)
    ).all()
    if not object_keys:
        object_keys = [document.object_key]
    workspace_id = session.scalar(
        select(KnowledgeBase.workspace_id).where(KnowledgeBase.id == document.knowledge_base_id)
    )
    session.add(
        AuditEvent(
            organization_id=principal.organization_id,
            workspace_id=workspace_id,
            actor_api_key_id=principal.api_key_id,
            action="document.deleted",
            resource_type="document",
            resource_id=document.id,
            details={"filename": document.filename},
        )
    )
    session.delete(document)
    session.commit()
    for object_key in object_keys:
        object_store.delete(object_key)


@router.post("/retrieval/search", response_model=SearchResponse)
def search_knowledge(
    payload: SearchRequest,
    context: tuple[Principal, Session] = Depends(_tenant_session_with_db),
) -> SearchResponse:
    principal, session = context
    _require_scope(principal, "search:read")
    if principal.workspace_id is not None:
        allowed = set(
            session.scalars(
                select(KnowledgeBase.id).where(KnowledgeBase.workspace_id == principal.workspace_id)
            )
        )
        if set(payload.knowledge_base_ids) - allowed:
            raise HTTPException(status_code=404, detail="Knowledge base not found")
    query_vector = func.plainto_tsquery("simple", payload.query)
    rank = func.ts_rank_cd(func.to_tsvector("simple", DocumentChunk.content), query_vector)
    query = (
        select(DocumentChunk, Document, DocumentVersion, rank.label("score"))
        .join(Document, Document.id == DocumentChunk.document_id)
        .join(DocumentVersion, DocumentVersion.id == DocumentChunk.document_version_id)
        .where(
            Document.current_version_id == DocumentVersion.id,
            DocumentVersion.status == "completed",
            func.to_tsvector("simple", DocumentChunk.content).op("@@")(query_vector),
        )
    )
    if payload.knowledge_base_ids:
        query = query.where(Document.knowledge_base_id.in_(payload.knowledge_base_ids))
    rows = session.execute(query.order_by(rank.desc()).limit(payload.limit)).all()
    return SearchResponse(
        results=[
            SearchResult(
                document_id=document.id,
                knowledge_base_id=document.knowledge_base_id,
                filename=version.filename,
                chunk_id=chunk.id,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                score=float(score),
            )
            for chunk, document, version, score in cast(
                list[tuple[DocumentChunk, Document, DocumentVersion, float]], rows
            )
        ]
    )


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
        application_id=old_key.application_id,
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

import base64
import importlib.util
import json
import os
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, func, select, text, update
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from apps.api.main import app
from apps.worker.main import claim_job, process_job
from packages.core.config import get_settings
from packages.core.database import bind_api_key, clear_tenant
from packages.core.rate_limit import limiter
from packages.identity.api_keys import inspect_key, issue_key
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
    User,
    Workspace,
)
from packages.identity.user_tokens import ProviderConfiguration, UserTokenVerifier

pytestmark = pytest.mark.integration


def _test_database_url(name: str, message: str) -> str:
    url = os.environ.get(name)
    if url:
        return url
    if os.environ.get("CI", "").lower() == "true":
        pytest.fail(f"CI configuration is missing {name}")
    pytest.skip(message)


@dataclass(frozen=True)
class Tenant:
    organization_id: uuid.UUID
    user_id: uuid.UUID
    key_id: uuid.UUID
    api_key: str
    key_digest: str


@dataclass(frozen=True)
class WorkspacePair:
    organization_id: uuid.UUID
    workspace_a_id: uuid.UUID
    workspace_b_id: uuid.UUID
    workspace_a_key: str
    workspace_b_key: str


@pytest.fixture(scope="session")
def runtime_engine():
    url = _test_database_url(
        "OMNIMIND_TEST_DATABASE_URL",
        "Set OMNIMIND_TEST_DATABASE_URL and apply Alembic migrations to run PostgreSQL tests",
    )
    engine = create_engine(url, pool_size=1, max_overflow=0, pool_pre_ping=True)
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def bootstrap_engine():
    url = _test_database_url(
        "OMNIMIND_TEST_BOOTSTRAP_DATABASE_URL",
        "Set OMNIMIND_TEST_BOOTSTRAP_DATABASE_URL to run PostgreSQL tests",
    )
    engine = create_engine(url, pool_size=2, max_overflow=0, pool_pre_ping=True)
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def worker_engine():
    url = _test_database_url(
        "OMNIMIND_TEST_WORKER_DATABASE_URL",
        "Set OMNIMIND_TEST_WORKER_DATABASE_URL for worker integration tests",
    )
    engine = create_engine(url, pool_size=2, max_overflow=0)
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def migration_engine():
    url = _test_database_url(
        "OMNIMIND_MIGRATION_DATABASE_URL",
        "Set OMNIMIND_MIGRATION_DATABASE_URL to seed trusted user identities in PostgreSQL tests",
    )
    engine = create_engine(url, pool_size=2, max_overflow=0, pool_pre_ping=True)
    yield engine
    engine.dispose()


@pytest.fixture
def identity_client(monkeypatch):
    async def allow(_subject):
        return True, 60

    monkeypatch.setattr(limiter, "allow", allow)
    had_verifier = hasattr(app.state, "user_token_verifier")
    old_verifier = getattr(app.state, "user_token_verifier", None)
    client = TestClient(app)
    try:
        yield client
    finally:
        client.close()
        if had_verifier:
            app.state.user_token_verifier = old_verifier
        else:
            delattr(app.state, "user_token_verifier")


def _rsa_identity_material(kid: str = "local-key-1"):
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    numbers = private_key.public_key().public_numbers()

    def encode_integer(value: int) -> str:
        size = max(1, (value.bit_length() + 7) // 8)
        return base64.urlsafe_b64encode(value.to_bytes(size, "big")).rstrip(b"=").decode()

    jwk = {
        "kty": "RSA",
        "kid": kid,
        "use": "sig",
        "key_ops": ["verify"],
        "alg": "RS256",
        "n": encode_integer(numbers.n),
        "e": encode_integer(numbers.e),
    }
    return private_key, jwk


def _signed_identity_token(
    private_key,
    *,
    subject: str,
    client_id: str,
    issuer: str = "https://idp.example.test/realm",
    audience: str = "omnimind-api",
    kid: str = "local-key-1",
) -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "iss": issuer,
            "sub": subject,
            "aud": audience,
            "exp": now + 120,
            "nbf": now - 1,
            "azp": client_id,
        },
        private_key,
        algorithm="RS256",
        headers={"kid": kid},
    )


def _link_identity(migration_engine, organization_id, user_id, issuer, subject) -> None:
    with Session(migration_engine) as session:
        session.add(
            ExternalUserIdentity(
                id=uuid.uuid4(),
                organization_id=organization_id,
                user_id=user_id,
                issuer=issuer,
                subject=subject,
            )
        )
        session.commit()


def _configure_identity_verifier(client, providers, jwk) -> None:
    client.app.state.user_token_verifier = UserTokenVerifier(
        providers, jwks_fetch=lambda _url: {"keys": [jwk]}
    )


def _identity_provider(organization_id, application_id, client_id="bank-server"):
    return ProviderConfiguration(
        organization_id=organization_id,
        issuer="https://idp.example.test/realm",
        audience="omnimind-api",
        jwks_url="https://idp.example.test/realm/jwks",
        clients={client_id: application_id},
    )


def _bootstrap_tenant(bootstrap_engine, *, expires_at=None) -> Tenant:
    organization_id, user_id = uuid.uuid4(), uuid.uuid4()
    material = issue_key(
        organization_id=organization_id,
        name="Integration owner",
        scopes=[
            "organizations:read",
            "workspaces:read",
            "workspaces:write",
            "api_keys:manage",
            "knowledge:read",
            "knowledge:write",
            "search:read",
        ],
        expires_at=expires_at or datetime.now(UTC) + timedelta(days=60),
    )
    with Session(bootstrap_engine) as session:
        session.execute(
            text(
                "SELECT * FROM public.omnimind_bootstrap_organization("
                ":org_id, :org_name, :slug, :user_id, :email, :display_name, "
                ":key_id, :key_prefix, :key_digest, CAST(:scopes AS jsonb), :expires_at)"
            ),
            {
                "org_id": organization_id,
                "org_name": f"Tenant {organization_id.hex[:10]}",
                "slug": f"tenant-{organization_id.hex[:20]}",
                "user_id": user_id,
                "email": f"owner-{organization_id.hex}@example.test",
                "display_name": "Test owner",
                "key_id": material.record.id,
                "key_prefix": material.record.key_prefix,
                "key_digest": material.record.key_digest,
                "scopes": json.dumps(material.record.scopes),
                "expires_at": material.record.expires_at,
            },
        )
        session.commit()
    inspected = inspect_key(material.secret)
    assert inspected is not None
    return Tenant(organization_id, user_id, material.record.id, material.secret, inspected[1])


@pytest.fixture
def tenants(bootstrap_engine, runtime_engine) -> tuple[Tenant, Tenant, uuid.UUID, uuid.UUID]:
    first, second = _bootstrap_tenant(bootstrap_engine), _bootstrap_tenant(bootstrap_engine)
    first_workspace_id, second_workspace_id = uuid.uuid4(), uuid.uuid4()
    with Session(runtime_engine) as session:
        bind_api_key(session, first.key_id, first.key_digest)
        session.add(
            Workspace(
                id=first_workspace_id,
                organization_id=first.organization_id,
                name="A workspace",
                slug="a",
            )
        )
        session.commit()
        clear_tenant(session)
    with Session(runtime_engine) as session:
        bind_api_key(session, second.key_id, second.key_digest)
        session.add(
            Workspace(
                id=second_workspace_id,
                organization_id=second.organization_id,
                name="B workspace",
                slug="b",
            )
        )
        session.commit()
        clear_tenant(session)
    return first, second, first_workspace_id, second_workspace_id


@pytest.fixture
def same_org_workspaces(bootstrap_engine, runtime_engine) -> WorkspacePair:
    tenant = _bootstrap_tenant(bootstrap_engine)
    workspace_a_id, workspace_b_id = uuid.uuid4(), uuid.uuid4()
    workspace_a = Workspace(
        id=workspace_a_id,
        organization_id=tenant.organization_id,
        name="Workspace A",
        slug="workspace-a",
    )
    workspace_b = Workspace(
        id=workspace_b_id,
        organization_id=tenant.organization_id,
        name="Workspace B",
        slug="workspace-b",
    )
    scopes = ["knowledge:read", "knowledge:write", "search:read"]

    with Session(runtime_engine) as session:
        bind_api_key(session, tenant.key_id, tenant.key_digest)
        session.add_all([workspace_a, workspace_b])
        session.flush()
        key_a = issue_key(
            organization_id=tenant.organization_id,
            name="Workspace A integration",
            scopes=scopes,
            workspace_id=workspace_a_id,
        )
        key_b = issue_key(
            organization_id=tenant.organization_id,
            name="Workspace B integration",
            scopes=scopes,
            workspace_id=workspace_b_id,
        )
        session.add_all([key_a.record, key_b.record])
        session.commit()
        clear_tenant(session)

    return WorkspacePair(
        organization_id=tenant.organization_id,
        workspace_a_id=workspace_a_id,
        workspace_b_id=workspace_b_id,
        workspace_a_key=key_a.secret,
        workspace_b_key=key_b.secret,
    )


def _read_rows(session: Session, model):
    return session.scalars(select(model)).all()


def test_organization_workspace_membership_and_user_isolation(runtime_engine, tenants) -> None:
    first, second, first_ws, _ = tenants
    with Session(runtime_engine) as session:
        bind_api_key(session, first.key_id, first.key_digest)
        assert [row.id for row in _read_rows(session, Workspace)] == [first_ws]
        assert [row.id for row in _read_rows(session, User)] == [first.user_id]
        memberships = session.scalars(select(Membership)).all()
        assert len(memberships) == 1 and memberships[0].user_id == first.user_id
        organizations = (
            session.execute(text("SELECT id FROM organizations ORDER BY id")).scalars().all()
        )
        assert organizations == [first.organization_id]
        assert second.organization_id not in organizations


def test_missing_context_and_forged_organization_setting_deny_access(
    runtime_engine, tenants
) -> None:
    first, _, _, _ = tenants
    with runtime_engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM workspaces")).scalar_one() == 0
        connection.execute(
            text("SELECT set_config('omnimind.organization_id', :org, true)"),
            {"org": str(first.organization_id)},
        )
        assert connection.execute(text("SELECT count(*) FROM workspaces")).scalar_one() == 0


def test_tenant_a_cannot_update_or_delete_tenant_b_resources(runtime_engine, tenants) -> None:
    first, second, _, second_ws = tenants
    with Session(runtime_engine) as session:
        bind_api_key(session, first.key_id, first.key_digest)
        updated = session.execute(
            update(Workspace).where(Workspace.id == second_ws).values(name="intruded")
        )
        deleted = session.execute(delete(Workspace).where(Workspace.id == second_ws))
        session.commit()
        assert updated.rowcount == 0
        assert deleted.rowcount == 0
        clear_tenant(session)
    with Session(runtime_engine) as session:
        bind_api_key(session, second.key_id, second.key_digest)
        workspace = session.get(Workspace, second_ws)
        assert workspace is not None and workspace.name == "B workspace"


def test_cross_tenant_composite_foreign_keys_reject_membership_and_api_key(
    runtime_engine, tenants
) -> None:
    first, second, _, second_ws = tenants
    with Session(runtime_engine) as session:
        bind_api_key(session, first.key_id, first.key_digest)
        session.add(
            Membership(organization_id=first.organization_id, user_id=second.user_id, role="owner")
        )
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()
        clear_tenant(session)
    with Session(runtime_engine) as session:
        bind_api_key(session, first.key_id, first.key_digest)
        bad_material = issue_key(
            organization_id=first.organization_id,
            name="cross tenant workspace reference",
            scopes=["workspaces:read"],
            workspace_id=second_ws,
        )
        session.add(bad_material.record)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()
        clear_tenant(session)


def test_runtime_role_cannot_bypass_rls_or_change_schema(runtime_engine, tenants) -> None:
    _, _, _, _ = tenants
    with runtime_engine.connect() as connection:
        role = connection.execute(
            text(
                "SELECT current_user, r.rolsuper, r.rolbypassrls, r.rolcreatedb, r.rolcreaterole "
                "FROM pg_roles r WHERE r.rolname = current_user"
            )
        ).one()
        assert role.current_user == "omnimind_runtime"
        assert (
            not role.rolsuper
            and not role.rolbypassrls
            and not role.rolcreatedb
            and not role.rolcreaterole
        )
        with pytest.raises(DBAPIError):
            connection.execute(text("CREATE TABLE public.runtime_must_not_migrate(id integer)"))
        connection.rollback()
        with pytest.raises(DBAPIError):
            connection.execute(
                text(
                    "INSERT INTO public.organizations(id, name, slug) "
                    "VALUES (gen_random_uuid(), 'forged', 'forged-runtime')"
                )
            )
        connection.rollback()
        with pytest.raises(DBAPIError):
            connection.execute(text("DELETE FROM public.audit_events"))
        connection.rollback()
        with pytest.raises(DBAPIError):
            connection.execute(text("ALTER TABLE public.workspaces DISABLE ROW LEVEL SECURITY"))
        connection.rollback()
        with pytest.raises(DBAPIError):
            connection.execute(
                text("CREATE POLICY runtime_must_not_add ON public.workspaces USING (true)")
            )
        connection.rollback()
        assert connection.execute(
            text(
                "SELECT has_column_privilege(current_user, 'public.ingestion_jobs', "
                "'created_at', 'SELECT')"
            )
        ).scalar_one()
        assert connection.execute(text("SELECT created_at FROM public.ingestion_jobs")).all() == []
        with pytest.raises(DBAPIError):
            connection.execute(text("SELECT state FROM public.ingestion_jobs")).all()
        connection.rollback()
        with pytest.raises(DBAPIError):
            connection.execute(text("SELECT * FROM public.ingestion_jobs")).all()
        connection.rollback()
        with pytest.raises(DBAPIError):
            connection.execute(
                text("SELECT * FROM public.omnimind_claim_ingestion_job('runtime-test', 300)")
            ).all()
        connection.rollback()
        connection.execute(text("SET row_security = off"))
        with pytest.raises(DBAPIError):
            connection.execute(text("SELECT * FROM public.workspaces")).all()
        connection.rollback()


def test_test_role_is_non_owner_and_does_not_bypass_rls() -> None:
    url = os.environ.get("OMNIMIND_TEST_ROLE_DATABASE_URL")
    if not url:
        pytest.skip("Set OMNIMIND_TEST_ROLE_DATABASE_URL to verify the dedicated test role")
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            role = connection.execute(
                text(
                    "SELECT current_user, r.rolsuper, r.rolbypassrls "
                    "FROM pg_roles r WHERE r.rolname = current_user"
                )
            ).one()
            assert role.current_user == "omnimind_test"
            assert not role.rolsuper and not role.rolbypassrls
            with pytest.raises(DBAPIError):
                connection.execute(
                    text("CREATE TABLE public.test_role_must_not_migrate(id integer)")
                )
            connection.rollback()
    finally:
        engine.dispose()


def test_transaction_local_context_resets_after_pool_reuse_and_rollback(
    runtime_engine, tenants
) -> None:
    first, second, first_ws, second_ws = tenants
    with Session(runtime_engine) as session:
        backend_pid = session.execute(text("SELECT pg_backend_pid()")).scalar_one()
        bind_api_key(session, first.key_id, first.key_digest)
        assert [w.id for w in _read_rows(session, Workspace)] == [first_ws]
        session.commit()
        clear_tenant(session)
    with Session(runtime_engine) as session:
        assert session.execute(text("SELECT pg_backend_pid()")).scalar_one() == backend_pid
        assert session.execute(
            text("SELECT current_setting('omnimind.api_key_id', true)")
        ).scalar_one() in (None, "")
        assert _read_rows(session, Workspace) == []
        bind_api_key(session, second.key_id, second.key_digest)
        assert [w.id for w in _read_rows(session, Workspace)] == [second_ws]
        session.rollback()
        clear_tenant(session)
        assert session.execute(
            text("SELECT current_setting('omnimind.api_key_digest', true)")
        ).scalar_one() in (None, "")


def test_nested_rollback_keeps_parent_context_and_cannot_rebind_tenant(
    runtime_engine, tenants
) -> None:
    first, second, first_ws, _ = tenants
    with Session(runtime_engine) as session:
        bind_api_key(session, first.key_id, first.key_digest)
        nested = session.begin_nested()
        assert [w.id for w in _read_rows(session, Workspace)] == [first_ws]
        nested.rollback()
        assert [w.id for w in _read_rows(session, Workspace)] == [first_ws]
        with pytest.raises(RuntimeError):
            bind_api_key(session, second.key_id, second.key_digest)
        clear_tenant(session)


def test_expired_api_key_is_rejected(bootstrap_engine, monkeypatch) -> None:
    expired = _bootstrap_tenant(
        bootstrap_engine, expires_at=datetime.now(UTC) - timedelta(minutes=1)
    )

    async def allow(_subject):
        return True, 60

    monkeypatch.setattr(limiter, "allow", allow)
    response = TestClient(app).get(
        "/v1/organizations", headers={"Authorization": f"Bearer {expired.api_key}"}
    )
    assert response.status_code == 401


def test_bootstrap_role_can_only_call_explicit_provisioning_function(bootstrap_engine) -> None:
    with Session(bootstrap_engine) as session:
        with pytest.raises(DBAPIError):
            session.execute(text("SELECT * FROM organizations"))
        session.rollback()
        with pytest.raises(DBAPIError):
            session.execute(
                text(
                    "INSERT INTO organizations(id, name, slug) VALUES (gen_random_uuid(), 'x', 'x')"
                )
            )
        session.rollback()


def test_api_key_create_rotation_revocation_scopes_and_last_used(
    runtime_engine, tenants, monkeypatch
) -> None:
    first, _, first_ws, second_ws = tenants

    async def allow(_subject):
        return True, 60

    monkeypatch.setattr(limiter, "allow", allow)
    client = TestClient(app)
    auth = {"Authorization": f"Bearer {first.api_key}"}
    create = client.post(
        "/v1/api-keys",
        headers=auth,
        json={
            "name": "workspace key",
            "scopes": ["workspaces:read"],
            "workspace_id": str(first_ws),
        },
    )
    assert create.status_code == 201
    body = create.json()
    assert "secret" in body and body["api_key"]["key_prefix"] in body["secret"]
    key_secret = body["secret"]
    assert (
        client.get("/v1/workspaces", headers={"Authorization": f"Bearer {key_secret}"}).status_code
        == 200
    )
    assert (
        client.get(
            f"/v1/workspaces/{second_ws}",
            headers={"Authorization": f"Bearer {key_secret}"},
        ).status_code
        == 404
    )
    workspace_key_material = inspect_key(key_secret)
    assert workspace_key_material is not None
    with Session(runtime_engine) as session:
        bind_api_key(session, workspace_key_material[0], workspace_key_material[1])
        assert [workspace.id for workspace in _read_rows(session, Workspace)] == [first_ws]
        visible_keys = session.scalars(select(ApiKey)).all()
        assert [key.key_prefix for key in visible_keys] == [body["api_key"]["key_prefix"]]
        visible_audit = session.scalars(select(AuditEvent)).all()
        assert visible_audit and all(event.workspace_id == first_ws for event in visible_audit)
        clear_tenant(session)
    assert "secret" not in client.get("/v1/api-keys", headers=auth).json()[0]
    escalation = client.post(
        "/v1/api-keys",
        headers={"Authorization": f"Bearer {key_secret}"},
        json={"name": "scope escalation", "scopes": ["api_keys:manage"]},
    )
    assert escalation.status_code == 403
    rotated = client.post(f"/v1/api-keys/{body['api_key']['id']}/rotate", headers=auth)
    assert rotated.status_code == 200
    assert (
        client.get("/v1/workspaces", headers={"Authorization": f"Bearer {key_secret}"}).status_code
        == 401
    )
    replacement = rotated.json()["secret"]
    assert (
        client.get("/v1/workspaces", headers={"Authorization": f"Bearer {replacement}"}).status_code
        == 200
    )
    replacement_id = rotated.json()["api_key"]["id"]
    assert client.delete(f"/v1/api-keys/{replacement_id}", headers=auth).status_code == 204
    assert (
        client.get("/v1/workspaces", headers={"Authorization": f"Bearer {replacement}"}).status_code
        == 401
    )
    with Session(runtime_engine) as session:
        bind_api_key(session, first.key_id, first.key_digest)
        record = session.scalar(select(ApiKey).where(ApiKey.id == first.key_id))
        assert record is not None and record.last_used_at is not None
        audit_actions = set(
            session.scalars(
                select(AuditEvent.action).where(AuditEvent.organization_id == first.organization_id)
            ).all()
        )
        assert {"api_key.created", "api_key.rotated", "api_key.revoked"} <= audit_actions


def test_organization_bootstrap_endpoint_is_scoped_and_returns_one_time_key(monkeypatch) -> None:
    if not os.environ.get("OMNIMIND_TEST_BOOTSTRAP_DATABASE_URL"):
        if os.environ.get("CI", "").lower() == "true":
            pytest.fail("CI requires OMNIMIND_TEST_BOOTSTRAP_DATABASE_URL")
        pytest.skip("Set OMNIMIND_TEST_BOOTSTRAP_DATABASE_URL to test organization bootstrap")

    async def allow(_subject):
        return True, 60

    monkeypatch.setattr(limiter, "allow", allow)
    client = TestClient(app)
    denied = client.post(
        "/v1/organizations",
        json={
            "name": "Denied",
            "slug": "denied",
            "owner_email": "x@example.test",
            "owner_name": "X",
        },
    )
    assert denied.status_code == 401
    invalid = client.post(
        "/v1/organizations",
        headers={"X-OmniMind-Bootstrap-Key": "invalid-bootstrap-credential"},
        json={
            "name": "Invalid credential",
            "slug": f"invalid-{uuid.uuid4().hex}",
            "owner_email": "invalid@example.test",
            "owner_name": "Invalid",
        },
    )
    assert invalid.status_code == 401
    response = client.post(
        "/v1/organizations",
        headers={"X-OmniMind-Bootstrap-Key": get_settings().bootstrap_api_key},
        json={
            "name": "Bootstrapped",
            "slug": f"boot-{uuid.uuid4().hex}",
            "owner_email": f"new-{uuid.uuid4().hex}@example.test",
            "owner_name": "Owner",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["api_key"].startswith("omni_v1_")
    assert (
        client.get(
            f"/v1/organizations/{body['organization']['id']}",
            headers={"Authorization": f"Bearer {body['api_key']}"},
        ).status_code
        == 200
    )


def test_membership_and_workspace_identifiers_from_client_cannot_switch_tenant(
    tenants, monkeypatch
) -> None:
    first, second, _, _ = tenants

    async def allow(_subject):
        return True, 60

    monkeypatch.setattr(limiter, "allow", allow)
    response = TestClient(app).post(
        "/v1/workspaces",
        headers={"Authorization": f"Bearer {first.api_key}"},
        json={
            "name": "Client tenant injection",
            "slug": f"inject-{uuid.uuid4().hex}",
            "organization_id": str(second.organization_id),
        },
    )
    assert response.status_code == 201
    assert response.json()["organization_id"] == str(first.organization_id)


def test_document_upload_background_index_search_and_delete(
    tenants, runtime_engine, worker_engine, monkeypatch
) -> None:
    first, second, first_ws, _ = tenants

    async def allow(_subject):
        return True, 60

    monkeypatch.setattr(limiter, "allow", allow)
    client = TestClient(app)
    auth = {"Authorization": f"Bearer {first.api_key}"}
    created = client.post(
        "/v1/knowledge-bases",
        headers=auth,
        json={"name": "Policies", "workspace_id": str(first_ws)},
    )
    assert created.status_code == 201, created.text
    base_id = created.json()["id"]
    uploaded = client.post(
        f"/v1/knowledge-bases/{base_id}/documents",
        headers=auth,
        files={"file": ("refund-policy.txt", b"Refunds are available within thirty days.")},
    )
    assert uploaded.status_code == 202, uploaded.text
    document = uploaded.json()
    worker_id = f"test-worker-{uuid.uuid4()}"
    worker_factory = sessionmaker(bind=worker_engine, expire_on_commit=False)

    def process_until_document(target_id: uuid.UUID) -> None:
        for _ in range(50):
            claimed = claim_job(worker_engine, worker_id, 300)
            if claimed is None:
                time.sleep(0.1)
                continue
            process_job(worker_factory, claimed, worker_id)
            if claimed.document_id == target_id:
                return
        pytest.fail("Worker did not claim the requested document job")

    process_until_document(uuid.UUID(document["id"]))
    document = client.get(f"/v1/documents/{document['id']}", headers=auth).json()
    assert document["status"] == "completed"

    second_auth = {"Authorization": f"Bearer {second.api_key}"}
    second_base = client.post(
        "/v1/knowledge-bases", headers=second_auth, json={"name": "Private policies"}
    )
    assert second_base.status_code == 201, second_base.text
    second_document = client.post(
        f"/v1/knowledge-bases/{second_base.json()['id']}/documents",
        headers=second_auth,
        files={"file": ("private.txt", b"Refunds are never permitted for tenant B.")},
    )
    assert second_document.status_code == 202, second_document.text
    process_until_document(uuid.UUID(second_document.json()["id"]))

    results = client.post(
        "/v1/retrieval/search",
        headers=auth,
        json={"query": "refunds", "knowledge_base_ids": [base_id]},
    )
    assert results.status_code == 200, results.text
    assert {item["document_id"] for item in results.json()["results"]} == {document["id"]}
    assert "Refunds are available" in results.json()["results"][0]["content"]

    replaced = client.post(
        f"/v1/knowledge-bases/{base_id}/documents",
        headers=auth,
        data={"document_id": document["id"]},
        files={"file": ("refund-policy-v2.txt", b"Refunds are limited to fourteen days.")},
    )
    assert replaced.status_code == 202, replaced.text
    old_evidence = client.post("/v1/retrieval/search", headers=auth, json={"query": "thirty days"})
    assert old_evidence.json()["results"][0]["content"] == (
        "Refunds are available within thirty days."
    )
    versions = client.get(f"/v1/documents/{document['id']}/versions", headers=auth).json()
    assert [version["version_number"] for version in versions] == [2, 1]
    process_until_document(uuid.UUID(document["id"]))
    new_evidence = client.post(
        "/v1/retrieval/search", headers=auth, json={"query": "fourteen days"}
    )
    assert new_evidence.json()["results"][0]["content"] == ("Refunds are limited to fourteen days.")
    failed_replacement = client.post(
        f"/v1/knowledge-bases/{base_id}/documents",
        headers=auth,
        data={"document_id": document["id"]},
        files={"file": ("refund-policy-bad.txt", b"\xff")},
    )
    assert failed_replacement.status_code == 202, failed_replacement.text
    process_until_document(uuid.UUID(document["id"]))
    retained_evidence = client.post(
        "/v1/retrieval/search", headers=auth, json={"query": "fourteen days"}
    )
    assert retained_evidence.json()["results"][0]["content"] == (
        "Refunds are limited to fourteen days."
    )
    final_versions = client.get(f"/v1/documents/{document['id']}/versions", headers=auth).json()
    assert final_versions[0]["status"] == "queued"
    assert client.delete(f"/v1/documents/{document['id']}", headers=auth).status_code == 204
    assert (
        client.post("/v1/retrieval/search", headers=auth, json={"query": "refunds"}).json()[
            "results"
        ]
        == []
    )
    with Session(runtime_engine) as session:
        bind_api_key(session, first.key_id, first.key_digest)
        actions = session.scalars(
            select(AuditEvent.action).where(
                AuditEvent.resource_id.in_([uuid.UUID(base_id), uuid.UUID(document["id"])])
            )
        ).all()
        assert {"knowledge_base.created", "document.uploaded", "document.deleted"} <= set(actions)
        clear_tenant(session)


def test_workspace_api_keys_cannot_access_documents_in_sibling_workspace(
    same_org_workspaces, runtime_engine, worker_engine, monkeypatch
) -> None:
    workspaces = same_org_workspaces

    async def allow(_subject):
        return True, 60

    monkeypatch.setattr(limiter, "allow", allow)
    client = TestClient(app)
    auth_a = {"Authorization": f"Bearer {workspaces.workspace_a_key}"}
    auth_b = {"Authorization": f"Bearer {workspaces.workspace_b_key}"}

    knowledge_base_a = client.post(
        "/v1/knowledge-bases",
        headers=auth_a,
        json={"name": "Workspace A knowledge", "workspace_id": str(workspaces.workspace_a_id)},
    )
    knowledge_base_b = client.post(
        "/v1/knowledge-bases",
        headers=auth_b,
        json={"name": "Workspace B knowledge", "workspace_id": str(workspaces.workspace_b_id)},
    )
    assert knowledge_base_a.status_code == 201, knowledge_base_a.text
    assert knowledge_base_b.status_code == 201, knowledge_base_b.text
    knowledge_base_a_id = knowledge_base_a.json()["id"]
    knowledge_base_b_id = knowledge_base_b.json()["id"]

    document_a = client.post(
        f"/v1/knowledge-bases/{knowledge_base_a_id}/documents",
        headers=auth_a,
        files={"file": ("workspace-a.txt", b"Workspace A marker amber quartz.")},
    )
    document_b = client.post(
        f"/v1/knowledge-bases/{knowledge_base_b_id}/documents",
        headers=auth_b,
        files={"file": ("workspace-b.txt", b"Workspace B marker cobalt zephyr.")},
    )
    assert document_a.status_code == 202, document_a.text
    assert document_b.status_code == 202, document_b.text
    document_a_id = uuid.UUID(document_a.json()["id"])
    document_b_id = uuid.UUID(document_b.json()["id"])

    worker_id = f"same-org-workspace-test-{uuid.uuid4()}"
    worker_factory = sessionmaker(bind=worker_engine, expire_on_commit=False)

    def process_until_document(target_id: uuid.UUID) -> None:
        for _ in range(100):
            claimed = claim_job(worker_engine, worker_id, 300)
            if claimed is None:
                time.sleep(0.1)
                continue
            process_job(worker_factory, claimed, worker_id)
            if claimed.document_id == target_id:
                return
        pytest.fail(f"Worker did not claim document {target_id}")

    process_until_document(document_a_id)
    process_until_document(document_b_id)

    assert client.get(f"/v1/documents/{document_a_id}", headers=auth_a).status_code == 200
    assert client.get(f"/v1/documents/{document_b_id}", headers=auth_b).status_code == 200
    assert client.get(
        f"/v1/knowledge-bases/{knowledge_base_a_id}/documents", headers=auth_a
    ).json()[0]["id"] == str(document_a_id)
    assert client.get(
        f"/v1/knowledge-bases/{knowledge_base_b_id}/documents", headers=auth_b
    ).json()[0]["id"] == str(document_b_id)

    workspace_a_listing_of_b = client.get(
        f"/v1/knowledge-bases/{knowledge_base_b_id}/documents", headers=auth_a
    )
    assert workspace_a_listing_of_b.status_code == 200
    assert workspace_a_listing_of_b.json() == []
    assert client.get(f"/v1/documents/{document_b_id}", headers=auth_a).status_code == 404
    assert client.get(f"/v1/documents/{document_b_id}/versions", headers=auth_a).status_code == 404
    assert client.post(f"/v1/documents/{document_b_id}/reindex", headers=auth_a).status_code == 404
    assert client.delete(f"/v1/documents/{document_b_id}", headers=auth_a).status_code == 404

    cross_workspace_search = client.post(
        "/v1/retrieval/search",
        headers=auth_a,
        json={"query": "cobalt zephyr", "limit": 5},
    )
    assert cross_workspace_search.status_code == 200, cross_workspace_search.text
    assert cross_workspace_search.json()["results"] == []
    denied_knowledge_base_search = client.post(
        "/v1/retrieval/search",
        headers=auth_a,
        json={"query": "cobalt zephyr", "knowledge_base_ids": [knowledge_base_b_id]},
    )
    assert denied_knowledge_base_search.status_code == 404

    own_workspace_search = client.post(
        "/v1/retrieval/search",
        headers=auth_b,
        json={"query": "cobalt zephyr", "knowledge_base_ids": [knowledge_base_b_id]},
    )
    assert own_workspace_search.status_code == 200, own_workspace_search.text
    assert own_workspace_search.json()["results"][0]["document_id"] == str(document_b_id)
    visible_versions = client.get(f"/v1/documents/{document_b_id}/versions", headers=auth_b)
    assert visible_versions.status_code == 200
    assert len(visible_versions.json()) == 1

    key_a_material = inspect_key(workspaces.workspace_a_key)
    assert key_a_material is not None
    with Session(runtime_engine) as session:
        bind_api_key(session, key_a_material[0], key_a_material[1])
        assert session.get(KnowledgeBase, uuid.UUID(knowledge_base_a_id)) is not None
        assert session.get(Document, document_a_id) is not None
        assert session.get(KnowledgeBase, uuid.UUID(knowledge_base_b_id)) is None
        assert session.get(Document, document_b_id) is None
        assert (
            session.scalars(
                select(DocumentVersion).where(DocumentVersion.document_id == document_a_id)
            ).first()
            is not None
        )
        assert (
            session.scalars(
                select(DocumentVersion).where(DocumentVersion.document_id == document_b_id)
            ).all()
            == []
        )
        assert (
            session.scalars(
                select(DocumentChunk).where(DocumentChunk.document_id == document_b_id)
            ).all()
            == []
        )
        assert (
            session.scalars(
                select(DocumentChunk).where(DocumentChunk.document_id == document_a_id)
            ).first()
            is not None
        )
        # Runtime intentionally has column-only SELECT on jobs. Verify that RLS
        # exposes exactly the workspace A job without requesting restricted columns.
        assert len(session.scalars(select(IngestionJob.created_at)).all()) == 1

        document_update = session.execute(
            update(Document).where(Document.id == document_b_id).values(filename="tampered.txt")
        )
        version_update = session.execute(
            update(DocumentVersion)
            .where(DocumentVersion.document_id == document_b_id)
            .values(status="failed")
        )
        chunk_delete = session.execute(
            delete(DocumentChunk).where(DocumentChunk.document_id == document_b_id)
        )
        document_delete = session.execute(delete(Document).where(Document.id == document_b_id))
        session.commit()
        assert document_update.rowcount == 0
        assert version_update.rowcount == 0
        assert chunk_delete.rowcount == 0
        assert document_delete.rowcount == 0
        clear_tenant(session)

    document_b_after_denied_changes = client.get(f"/v1/documents/{document_b_id}", headers=auth_b)
    assert document_b_after_denied_changes.status_code == 200
    assert document_b_after_denied_changes.json()["filename"] == "workspace-b.txt"
    assert document_b_after_denied_changes.json()["status"] == "completed"


def test_knowledge_base_and_chunks_are_rls_scoped(runtime_engine, tenants) -> None:
    first, second, first_ws, _ = tenants
    base_id = uuid.uuid4()
    with Session(runtime_engine) as session:
        bind_api_key(session, first.key_id, first.key_digest)
        base = KnowledgeBase(
            id=base_id,
            organization_id=first.organization_id,
            workspace_id=first_ws,
            name="Tenant A knowledge",
        )
        session.add(base)
        session.commit()
        clear_tenant(session)
    with Session(runtime_engine) as session:
        bind_api_key(session, second.key_id, second.key_digest)
        assert session.get(KnowledgeBase, base_id) is None
        assert session.scalars(select(DocumentChunk)).all() == []
        clear_tenant(session)


def test_error_responses_include_request_correlation_id(monkeypatch) -> None:
    async def allow(_subject):
        return True, 60

    monkeypatch.setattr(limiter, "allow", allow)
    response = TestClient(app).get(
        "/v1/organizations", headers={"X-Request-ID": "security-test-42"}
    )
    assert response.status_code == 401
    assert response.headers["X-Request-ID"] == "security-test-42"
    assert response.json()["request_id"] == "security-test-42"
    assert response.json()["error"]["code"] == "http_401"


def test_redis_rate_limit_and_readiness_when_redis_is_available() -> None:
    settings = get_settings()
    with TestClient(app, client=(f"integration-{uuid.uuid4()}", 1234)) as client:
        readiness = client.get("/v1/ready")
        if readiness.status_code != 200:
            if os.environ.get("CI", "").lower() == "true":
                pytest.fail(f"CI requires healthy PostgreSQL and Redis: {readiness.text}")
            pytest.skip(
                "Redis is unavailable; run the Docker test stack for rate-limit verification"
            )
        for _ in range(settings.rate_limit_requests):
            assert client.get("/v1/organizations").status_code == 401
        assert client.get("/v1/organizations").status_code == 429


def test_worker_role_is_restricted_and_worker_context_is_tenant_scoped(
    worker_engine, tenants
) -> None:
    first, second, _, _ = tenants
    with Session(worker_engine) as session:
        role = session.execute(
            text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
        ).one()
        assert role == (False, False)
        with pytest.raises(DBAPIError):
            session.execute(text("ALTER TABLE documents DISABLE ROW LEVEL SECURITY"))
        session.rollback()

    from packages.core.database import bind_worker_organization

    with Session(worker_engine) as session:
        bind_worker_organization(session, first.organization_id, uuid.uuid4(), "unclaimed-worker")
        first_rows = session.scalars(select(Document)).all()
        first_jobs = session.scalars(select(IngestionJob)).all()
        assert first_rows == []
        assert first_jobs == []
        assert all(row.organization_id == first.organization_id for row in first_rows)
        assert all(job.organization_id == first.organization_id for job in first_jobs)
        clear_tenant(session)
        bind_worker_organization(session, second.organization_id, uuid.uuid4(), "unclaimed-worker")
        second_rows = session.scalars(select(Document)).all()
        second_jobs = session.scalars(select(IngestionJob)).all()
        assert second_rows == []
        assert second_jobs == []
        assert all(row.organization_id == second.organization_id for row in second_rows)
        assert {row.id for row in first_rows}.isdisjoint({row.id for row in second_rows})
        assert all(job.organization_id == second.organization_id for job in second_jobs)
        assert {job.id for job in first_jobs}.isdisjoint({job.id for job in second_jobs})
        clear_tenant(session)


def test_ingestion_retry_delay_is_bounded() -> None:
    from apps.worker.main import retry_delay_seconds

    assert retry_delay_seconds(0) == 2
    assert retry_delay_seconds(1) == 2
    assert retry_delay_seconds(4) == 16
    assert retry_delay_seconds(8) == 256
    assert retry_delay_seconds(20) == 300


def test_worker_reclaims_expired_lease_and_versions_reject_identity_updates(
    runtime_engine, worker_engine, tenants, monkeypatch
) -> None:
    first, _, first_ws, _ = tenants

    async def allow(_subject):
        return True, 60

    monkeypatch.setattr(limiter, "allow", allow)
    client = TestClient(app)
    auth = {"Authorization": f"Bearer {first.api_key}"}
    base = client.post(
        "/v1/knowledge-bases",
        headers=auth,
        json={"name": "Lease recovery", "workspace_id": str(first_ws)},
    )
    assert base.status_code == 201, base.text
    uploaded = client.post(
        f"/v1/knowledge-bases/{base.json()['id']}/documents",
        headers=auth,
        files={"file": ("lease.txt", b"Lease recovery evidence.")},
    )
    assert uploaded.status_code == 202, uploaded.text

    first_worker = f"interrupted-{uuid.uuid4()}"
    first_claim = claim_job(worker_engine, first_worker, 300)
    assert first_claim is not None
    with Session(worker_engine) as session:
        from packages.core.database import bind_worker_organization

        bind_worker_organization(session, first_claim.organization_id, first_claim.id, first_worker)
        session.execute(
            update(IngestionJob)
            .where(IngestionJob.id == first_claim.id)
            .values(locked_at=text("clock_timestamp() - interval '10 minutes'"))
        )
        session.commit()
        clear_tenant(session)

    restarted_worker = f"restarted-{uuid.uuid4()}"
    recovered = claim_job(worker_engine, restarted_worker, 300)
    assert recovered is not None
    assert recovered.id == first_claim.id
    assert recovered.attempt_count == first_claim.attempt_count + 1
    process_job(
        sessionmaker(bind=worker_engine, expire_on_commit=False),
        recovered,
        restarted_worker,
    )

    version_id = uuid.UUID(
        client.get(f"/v1/documents/{uploaded.json()['id']}/versions", headers=auth).json()[0]["id"]
    )
    with Session(runtime_engine) as session:
        bind_api_key(session, first.key_id, first.key_digest)
        version = session.get(DocumentVersion, version_id)
        assert version is not None
        version.checksum = "0" * 64
        with pytest.raises(DBAPIError):
            session.commit()
        session.rollback()
        clear_tenant(session)


def test_quickstart_sample_upload_and_search(tenants, worker_engine, monkeypatch) -> None:
    first, _, first_ws, _ = tenants

    async def allow(_subject):
        return True, 60

    monkeypatch.setattr(limiter, "allow", allow)
    client = TestClient(app)
    auth = {"Authorization": f"Bearer {first.api_key}"}
    base = client.post(
        "/v1/knowledge-bases",
        headers=auth,
        json={"name": "Quickstart sample", "workspace_id": str(first_ws)},
    )
    assert base.status_code == 201, base.text
    sample = Path("examples/refund-policy.md").read_bytes()
    uploaded = client.post(
        f"/v1/knowledge-bases/{base.json()['id']}/documents",
        headers=auth,
        files={"file": ("refund-policy.md", sample)},
    )
    assert uploaded.status_code == 202, uploaded.text
    document_id = uuid.UUID(uploaded.json()["id"])

    worker_id = f"quickstart-worker-{uuid.uuid4()}"
    worker_factory = sessionmaker(bind=worker_engine, expire_on_commit=False)
    for _ in range(50):
        claimed = claim_job(worker_engine, worker_id, 300)
        if claimed is None:
            time.sleep(0.1)
            continue
        process_job(worker_factory, claimed, worker_id)
        if claimed.document_id == document_id:
            break
    else:
        pytest.fail("Worker did not claim the quickstart sample document")

    response = client.post(
        "/v1/retrieval/search",
        headers=auth,
        json={
            "query": "refund request 30 calendar days",
            "knowledge_base_ids": [base.json()["id"]],
            "limit": 5,
        },
    )
    assert response.status_code == 200, response.text
    result = response.json()["results"][0]
    assert result["document_id"] == str(document_id)
    assert result["filename"] == "refund-policy.md"
    assert "30 calendar days" in result["content"]


def test_user_token_is_optional_and_valid_identity_is_audited(
    tenants, migration_engine, runtime_engine, identity_client
) -> None:
    first, _, _, _ = tenants
    issuer = "https://idp.example.test/realm"
    subject = "employee-identity-1"
    _link_identity(migration_engine, first.organization_id, first.user_id, issuer, subject)
    private_key, jwk = _rsa_identity_material()
    _configure_identity_verifier(
        identity_client,
        [_identity_provider(first.organization_id, first.key_id)],
        jwk,
    )
    auth = {"Authorization": f"Bearer {first.api_key}"}

    without_user = identity_client.get("/v1/organizations", headers=auth)
    assert without_user.status_code == 200, without_user.text

    with Session(runtime_engine) as session:
        bind_api_key(session, first.key_id, first.key_digest)
        assert (
            session.scalar(
                select(func.count(AuditEvent.id)).where(
                    AuditEvent.action.in_(["user_identity.accepted", "user_identity.rejected"])
                )
            )
            == 0
        )
        clear_tenant(session)

    token = _signed_identity_token(private_key, subject=subject, client_id="bank-server")
    with_user = identity_client.get(
        "/v1/organizations",
        headers={**auth, "X-OmniMind-User-Token": token},
    )
    assert with_user.status_code == 200, with_user.text

    with Session(runtime_engine) as session:
        bind_api_key(session, first.key_id, first.key_digest)
        accepted = session.scalar(
            select(AuditEvent).where(AuditEvent.action == "user_identity.accepted")
        )
        assert accepted is not None
        assert accepted.actor_api_key_id == first.key_id
        assert accepted.actor_user_id == first.user_id
        assert accepted.details == {"reason_code": "verified"}
        clear_tenant(session)


def test_invalid_user_token_rejects_without_key_only_fallback_and_is_audited(
    tenants, migration_engine, runtime_engine, identity_client
) -> None:
    first, _, _, _ = tenants
    _link_identity(
        migration_engine,
        first.organization_id,
        first.user_id,
        "https://idp.example.test/realm",
        "employee-identity-2",
    )
    trusted_private_key, jwk = _rsa_identity_material()
    attacker_private_key, _ = _rsa_identity_material()
    _configure_identity_verifier(
        identity_client,
        [_identity_provider(first.organization_id, first.key_id)],
        jwk,
    )
    forged = _signed_identity_token(
        attacker_private_key, subject="employee-identity-2", client_id="bank-server"
    )
    assert trusted_private_key is not attacker_private_key
    response = identity_client.get(
        "/v1/organizations",
        headers={
            "Authorization": f"Bearer {first.api_key}",
            "X-OmniMind-User-Token": forged,
        },
    )
    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Invalid user token"

    with Session(runtime_engine) as session:
        bind_api_key(session, first.key_id, first.key_digest)
        rejected = session.scalar(
            select(AuditEvent).where(AuditEvent.action == "user_identity.rejected")
        )
        assert rejected is not None
        assert rejected.actor_api_key_id == first.key_id
        assert rejected.actor_user_id is None
        assert rejected.details == {"reason_code": "signature_invalid"}
        clear_tenant(session)


def test_unlinked_inactive_and_cross_organization_users_are_rejected(
    tenants, migration_engine, identity_client
) -> None:
    first, second, _, _ = tenants
    issuer = "https://idp.example.test/realm"
    _link_identity(migration_engine, first.organization_id, first.user_id, issuer, "employee-a")
    private_key, jwk = _rsa_identity_material()
    _configure_identity_verifier(
        identity_client,
        [
            _identity_provider(first.organization_id, first.key_id, "bank-app-a"),
            _identity_provider(second.organization_id, second.key_id, "bank-app-b"),
        ],
        jwk,
    )

    for tenant, subject, client_id in (
        (first, "unknown-employee", "bank-app-a"),
        (second, "employee-a", "bank-app-b"),
    ):
        token = _signed_identity_token(private_key, subject=subject, client_id=client_id)
        response = identity_client.get(
            "/v1/organizations",
            headers={
                "Authorization": f"Bearer {tenant.api_key}",
                "X-OmniMind-User-Token": token,
            },
        )
        assert response.status_code == 401


def test_disabled_user_is_rejected(migration_engine, tenants, identity_client) -> None:
    first, _, _, _ = tenants
    issuer = "https://idp.example.test/realm"
    subject = "employee-disabled"
    _link_identity(migration_engine, first.organization_id, first.user_id, issuer, subject)
    with Session(migration_engine) as session:
        user = session.get(User, first.user_id)
        assert user is not None
        user.is_active = False
        session.commit()

    private_key, jwk = _rsa_identity_material()
    _configure_identity_verifier(
        identity_client,
        [_identity_provider(first.organization_id, first.key_id)],
        jwk,
    )
    token = _signed_identity_token(private_key, subject=subject, client_id="bank-server")
    response = identity_client.get(
        "/v1/organizations",
        headers={
            "Authorization": f"Bearer {first.api_key}",
            "X-OmniMind-User-Token": token,
        },
    )
    assert response.status_code == 401


def test_application_binding_survives_api_key_rotation(
    tenants, migration_engine, identity_client
) -> None:
    first, _, _, _ = tenants
    subject = "employee-rotation"
    _link_identity(
        migration_engine,
        first.organization_id,
        first.user_id,
        "https://idp.example.test/realm",
        subject,
    )
    owner_auth = {"Authorization": f"Bearer {first.api_key}"}
    created = identity_client.post(
        "/v1/api-keys",
        headers=owner_auth,
        json={"name": "Rotation test", "scopes": ["organizations:read", "api_keys:manage"]},
    )
    assert created.status_code == 201, created.text
    key_data = created.json()["api_key"]
    unbound_private_key, unbound_jwk = _rsa_identity_material()
    _configure_identity_verifier(
        identity_client,
        [_identity_provider(first.organization_id, first.key_id)],
        unbound_jwk,
    )
    unbound_token = _signed_identity_token(
        unbound_private_key, subject=subject, client_id="bank-server"
    )
    unbound = identity_client.get(
        "/v1/organizations",
        headers={
            "Authorization": f"Bearer {created.json()['secret']}",
            "X-OmniMind-User-Token": unbound_token,
        },
    )
    assert unbound.status_code == 401

    rotated = identity_client.post(f"/v1/api-keys/{key_data['id']}/rotate", headers=owner_auth)
    assert rotated.status_code == 200, rotated.text
    assert rotated.json()["api_key"]["application_id"] == key_data["application_id"]
    bound_private_key, bound_jwk = _rsa_identity_material()
    _configure_identity_verifier(
        identity_client,
        [
            _identity_provider(
                first.organization_id, uuid.UUID(key_data["application_id"]), "new-app"
            )
        ],
        bound_jwk,
    )
    token = _signed_identity_token(bound_private_key, subject=subject, client_id="new-app")
    response = identity_client.get(
        "/v1/organizations",
        headers={
            "Authorization": f"Bearer {rotated.json()['secret']}",
            "X-OmniMind-User-Token": token,
        },
    )
    assert response.status_code == 200, response.text


def test_external_identity_rls_and_tenant_foreign_key(runtime_engine, migration_engine, tenants):
    first, second, _, _ = tenants
    issuer = "https://idp.example.test/realm"
    _link_identity(migration_engine, first.organization_id, first.user_id, issuer, "tenant-a")
    _link_identity(migration_engine, second.organization_id, second.user_id, issuer, "tenant-b")

    with Session(runtime_engine) as session:
        bind_api_key(session, first.key_id, first.key_digest)
        visible = session.scalars(select(ExternalUserIdentity)).all()
        assert [(identity.organization_id, identity.user_id) for identity in visible] == [
            (first.organization_id, first.user_id)
        ]
        with pytest.raises(DBAPIError):
            session.execute(update(User).where(User.id == first.user_id).values(is_active=False))
            session.commit()
        session.rollback()
        clear_tenant(session)

    with Session(migration_engine) as session:
        session.add(
            ExternalUserIdentity(
                id=uuid.uuid4(),
                organization_id=first.organization_id,
                user_id=second.user_id,
                issuer=issuer,
                subject="invalid-cross-tenant-link",
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()


def test_trusted_identity_admin_command_links_disables_and_unlinks(
    migration_engine, tenants, monkeypatch
) -> None:
    module_spec = importlib.util.spec_from_file_location(
        "omnimind_manage_user_identity", Path("scripts/manage_user_identity.py")
    )
    assert module_spec is not None and module_spec.loader is not None
    manage_user_identity = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(manage_user_identity)

    first, _, _, _ = tenants
    issuer = "https://idp.example.test/realm"
    provider_settings = get_settings().model_copy(
        update={
            "environment": "development",
            "migration_database_url": os.environ["OMNIMIND_MIGRATION_DATABASE_URL"],
            "user_identity_providers": json.dumps(
                [
                    {
                        "organization_id": str(first.organization_id),
                        "issuer": issuer,
                        "audience": "omnimind-api",
                        "jwks_url": "https://idp.example.test/realm/jwks",
                        "clients": {"bank-server": str(first.key_id)},
                    }
                ]
            ),
        }
    )
    monkeypatch.setattr(manage_user_identity, "get_settings", lambda: provider_settings)
    common = [
        "--organization-id",
        str(first.organization_id),
        "--user-id",
        str(first.user_id),
    ]
    assert (
        manage_user_identity.main(
            [
                "link",
                *common,
                "--issuer",
                issuer,
                "--subject",
                "operator-linked-subject",
            ]
        )
        == 0
    )
    assert manage_user_identity.main(["disable", *common]) == 0
    assert (
        manage_user_identity.main(
            [
                "unlink",
                "--organization-id",
                str(first.organization_id),
                "--issuer",
                issuer,
                "--subject",
                "operator-linked-subject",
            ]
        )
        == 0
    )
    with Session(migration_engine) as session:
        user = session.get(User, first.user_id)
        assert user is not None and not user.is_active
        assert (
            session.scalar(
                select(ExternalUserIdentity).where(
                    ExternalUserIdentity.organization_id == first.organization_id,
                    ExternalUserIdentity.issuer == issuer,
                    ExternalUserIdentity.subject == "operator-linked-subject",
                )
            )
            is None
        )
        actions = set(
            session.scalars(
                select(AuditEvent.action).where(
                    AuditEvent.resource_id == first.user_id,
                    AuditEvent.action.in_(
                        ["user_identity.linked", "user.disabled", "user_identity.unlinked"]
                    ),
                )
            )
        )
        assert actions == {"user_identity.linked", "user.disabled", "user_identity.unlinked"}

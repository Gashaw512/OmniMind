import json
import os
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, select, text, update
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from apps.api.main import app
from packages.core.config import get_settings
from packages.core.database import bind_api_key, clear_tenant
from packages.core.rate_limit import limiter
from packages.identity.api_keys import inspect_key, issue_key
from packages.identity.models import (
    ApiKey,
    AuditEvent,
    DocumentChunk,
    KnowledgeBase,
    Membership,
    User,
    Workspace,
)

pytestmark = pytest.mark.integration


@dataclass(frozen=True)
class Tenant:
    organization_id: uuid.UUID
    user_id: uuid.UUID
    key_id: uuid.UUID
    api_key: str
    key_digest: str


@pytest.fixture(scope="session")
def runtime_engine():
    url = os.environ.get("OMNIMIND_TEST_DATABASE_URL")
    if not url:
        pytest.skip(
            "Set OMNIMIND_TEST_DATABASE_URL and apply Alembic migrations to run PostgreSQL tests"
        )
    engine = create_engine(url, pool_size=1, max_overflow=0, pool_pre_ping=True)
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def bootstrap_engine():
    url = os.environ.get("OMNIMIND_TEST_BOOTSTRAP_DATABASE_URL")
    if not url:
        pytest.skip("Set OMNIMIND_TEST_BOOTSTRAP_DATABASE_URL to run PostgreSQL tests")
    engine = create_engine(url, pool_size=2, max_overflow=0, pool_pre_ping=True)
    yield engine
    engine.dispose()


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
    tenants, runtime_engine, monkeypatch
) -> None:
    first, _, first_ws, _ = tenants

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
    document = client.get(f"/v1/documents/{document['id']}", headers=auth).json()
    assert document["status"] == "completed"
    results = client.post(
        "/v1/retrieval/search",
        headers=auth,
        json={"query": "refunds thirty days", "knowledge_base_ids": [base_id]},
    )
    assert results.status_code == 200, results.text
    assert results.json()["results"][0]["document_id"] == document["id"]
    assert "Refunds are available" in results.json()["results"][0]["content"]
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
        if client.get("/v1/ready").status_code != 200:
            pytest.skip(
                "Redis is unavailable; run the Docker test stack for rate-limit verification"
            )
        for _ in range(settings.rate_limit_requests):
            assert client.get("/v1/organizations").status_code == 401
        assert client.get("/v1/organizations").status_code == 429

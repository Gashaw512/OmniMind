import hashlib
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from apps.api.main import app
from packages.core.database import Base, get_session
from packages.identity.models import ApiKey, Organization


def test_api_key_can_only_read_its_organization() -> None:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    first_id, second_id = uuid.uuid4(), uuid.uuid4()
    with sessions.begin() as session:
        session.add_all(
            [
                Organization(id=first_id, name="First", slug="first"),
                Organization(id=second_id, name="Second", slug="second"),
                ApiKey(
                    organization_id=first_id,
                    name="first-key",
                    key_hash=hashlib.sha256(b"first-secret").hexdigest(),
                ),
            ]
        )

    def override_session():
        with sessions() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    try:
        client = TestClient(app)
        headers = {"Authorization": "Bearer first-secret"}
        response = client.get(f"/v1/organizations/{first_id}", headers=headers)
        assert response.status_code == 200
        assert response.json()["id"] == str(first_id)
        cross_tenant = client.get(f"/v1/organizations/{second_id}", headers=headers)
        assert cross_tenant.status_code == 404
        workspace = client.post(
            "/v1/workspaces", headers=headers, json={"name": "Default", "slug": "default"}
        )
        assert workspace.status_code == 201
        assert workspace.json()["organization_id"] == str(first_id)
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()

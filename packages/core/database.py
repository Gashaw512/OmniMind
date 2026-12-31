from collections.abc import Generator
from uuid import UUID

from sqlalchemy import Connection, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, SessionTransaction, sessionmaker

from packages.core.config import get_settings


class Base(DeclarativeBase):
    pass


settings = get_settings()
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=10,
    pool_recycle=1800,
)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
bootstrap_engine = (
    create_engine(settings.bootstrap_database_url, pool_pre_ping=True, pool_size=2, max_overflow=0)
    if settings.bootstrap_database_url
    else None
)
BootstrapSessionLocal = (
    sessionmaker(bind=bootstrap_engine, expire_on_commit=False) if bootstrap_engine else None
)


@event.listens_for(Session, "after_begin")
def _set_transaction_tenant(
    session: Session, transaction: SessionTransaction, connection: Connection
) -> None:
    worker_organization_id = session.info.get("worker_organization_id")
    if worker_organization_id is not None and connection.dialect.name == "postgresql":
        connection.execute(
            text(
                "select set_config('omnimind.worker_organization_id', :organization_id, true), "
                "set_config('omnimind.worker_job_id', :job_id, true), "
                "set_config('omnimind.worker_id', :worker_id, true)"
            ),
            {
                "organization_id": str(worker_organization_id),
                "job_id": str(session.info["worker_job_id"]),
                "worker_id": str(session.info["worker_id"]),
            },
        )
        return
    key_id = session.info.get("api_key_id")
    key_digest = session.info.get("api_key_digest")
    if key_id is not None and key_digest is not None and connection.dialect.name == "postgresql":
        connection.execute(
            text(
                "select set_config('omnimind.api_key_id', :key_id, true), "
                "set_config('omnimind.api_key_digest', :key_digest, true)"
            ),
            {"key_id": str(key_id), "key_digest": key_digest},
        )


class TenantContextError(RuntimeError):
    pass


def bind_api_key(session: Session, key_id: UUID, key_digest: str) -> None:
    """Bind a verified credential; RLS derives its tenant from this unforgeable pair."""
    existing_id = session.info.get("api_key_id")
    existing_digest = session.info.get("api_key_digest")
    if existing_id is not None and (existing_id != key_id or existing_digest != key_digest):
        raise TenantContextError("A database session cannot change API key context")
    if existing_id is None and session.in_nested_transaction():
        raise TenantContextError("API key context cannot first be bound inside a savepoint")
    session.info["api_key_id"] = key_id
    session.info["api_key_digest"] = key_digest
    if session.bind is not None and session.bind.dialect.name == "postgresql":
        session.execute(
            text(
                "select set_config('omnimind.api_key_id', :key_id, true), "
                "set_config('omnimind.api_key_digest', :key_digest, true)"
            ),
            {"key_id": str(key_id), "key_digest": key_digest},
        )


def bind_worker_organization(
    session: Session, organization_id: UUID, job_id: UUID, worker_id: str
) -> None:
    """Bind a worker transaction to the organization from its claimed database job."""
    existing = session.info.get("worker_organization_id")
    if existing is not None and (
        existing != organization_id
        or session.info.get("worker_job_id") != job_id
        or session.info.get("worker_id") != worker_id
    ):
        raise TenantContextError("A worker session cannot change organization context")
    if session.in_nested_transaction() and existing is None:
        raise TenantContextError("Worker context cannot first be bound inside a savepoint")
    session.info["worker_organization_id"] = organization_id
    session.info["worker_job_id"] = job_id
    session.info["worker_id"] = worker_id
    if session.bind is not None and session.bind.dialect.name == "postgresql":
        session.execute(
            text(
                "select set_config('omnimind.worker_organization_id', :organization_id, true), "
                "set_config('omnimind.worker_job_id', :job_id, true), "
                "set_config('omnimind.worker_id', :worker_id, true)"
            ),
            {
                "organization_id": str(organization_id),
                "job_id": str(job_id),
                "worker_id": worker_id,
            },
        )


def clear_tenant(session: Session) -> None:
    """End the transaction before dropping request context from this Session."""
    try:
        session.rollback()
    finally:
        session.info.pop("api_key_id", None)
        session.info.pop("api_key_digest", None)
        session.info.pop("worker_organization_id", None)
        session.info.pop("worker_job_id", None)
        session.info.pop("worker_id", None)


def get_session() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
    finally:
        try:
            clear_tenant(session)
        finally:
            session.close()


def get_bootstrap_session() -> Generator[Session, None, None]:
    if BootstrapSessionLocal is None:
        raise RuntimeError("Bootstrap database credentials are not configured")
    session = BootstrapSessionLocal()
    try:
        yield session
    finally:
        try:
            clear_tenant(session)
        finally:
            session.close()

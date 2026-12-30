from collections.abc import Generator

from sqlalchemy import Connection, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, SessionTransaction, sessionmaker

from packages.core.config import get_settings


class Base(DeclarativeBase):
    pass


settings = get_settings()
engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


@event.listens_for(Session, "after_begin")
def _set_transaction_tenant(
    session: Session, transaction: SessionTransaction, connection: Connection
) -> None:
    organization_id = session.info.get("organization_id")
    if organization_id is not None and connection.dialect.name == "postgresql":
        connection.execute(
            text("select set_config('omnimind.organization_id', :org, true)"),
            {"org": str(organization_id)},
        )


def bind_tenant(session: Session, organization_id: object) -> None:
    """Bind a tenant to the current transaction and all later transactions in this session."""
    session.info["organization_id"] = organization_id
    if session.bind is not None and session.bind.dialect.name == "postgresql":
        session.execute(
            text("select set_config('omnimind.organization_id', :org, true)"),
            {"org": str(organization_id)},
        )


def get_session() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()

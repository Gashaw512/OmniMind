from sqlalchemy import create_engine, text

from packages.core.config import get_settings


def main() -> None:
    settings = get_settings()
    if not settings.worker_database_url:
        raise SystemExit("worker database URL is not configured")
    engine = create_engine(settings.worker_database_url, pool_pre_ping=True, pool_size=1)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()

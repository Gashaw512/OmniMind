# Installation

## Docker Compose

Copy `.env.example` to `.env`, replace the database passwords and set a random bootstrap credential and API-key pepper (at least 32 random bytes). Then run:

```bash
docker compose up --build -d
```

Compose initializes PostgreSQL roles on a fresh volume, runs Alembic as the migration role, starts Redis and then starts the API. Uploaded files use the named `omnimind_files` volume. The local file store is suitable for development; production deployments should mount durable, protected storage and back it up.

OpenAPI is at `http://localhost:8000/v1/docs`. Health and readiness are `/v1/health` and `/v1/ready`.

## Python

For API development without Docker, install the package with `python -m pip install -e ".[dev]"` and configure the database, bootstrap, pepper, and Redis environment variables from `.env.example`. Apply migrations with the migration-only URL:

```bash
alembic upgrade head
uvicorn apps.api.main:app --reload
```

The database must be initialized with `infrastructure/docker/init-roles.sql` or equivalent role provisioning before applying migrations.

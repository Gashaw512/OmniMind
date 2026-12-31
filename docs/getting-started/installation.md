# Installation

The quickest local setup uses Docker Compose v2, Python 3.12+ for commands and checks, and Git. The Compose stack is configured for PostgreSQL 16, Redis 7, migrations, the API, and a separate worker. The pinned PostgreSQL 16/Redis deployment has not yet been verified in this environment.

## Start the local stack

```bash
cp .env.example .env
```

Replace the example role passwords. Set a strong random `OMNIMIND_BOOTSTRAP_API_KEY` and a separate `OMNIMIND_API_KEY_PEPPER` containing at least 32 random bytes. Start the services:

```bash
docker compose up --build --wait -d
curl -fsS http://localhost:8000/v1/ready
```

Compose applies Alembic migrations before starting the API and worker. Open the API at `http://localhost:8000/v1/docs`. To bootstrap an organization, upload the included sample policy, wait for processing, and search it, follow the [quickstart](quickstart.md).

The database role initializer runs only when PostgreSQL creates a new data volume. If the volume already exists, the initializer will not add missing roles. See [Docker operations](../deployment/docker.md) and the [security model](../security/model.md).

## Host-run development

For running Python processes outside Compose, installing development dependencies, or configuring test database URLs, follow [development setup](../development/setup.md). The API and worker must use the same `OMNIMIND_STORAGE_PATH`; migrations run with the separate migration role.

## Stop the services

```bash
docker compose down
```

This preserves named database and file volumes. `docker compose down -v` deletes both.

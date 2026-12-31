# Development setup

## Prerequisites

- Python 3.12 or later
- Docker Desktop with Docker Compose v2, or an equivalent PostgreSQL/Redis environment
- Git

## Install and run

```bash
git clone https://github.com/Gashaw512/OmniMind.git
cd OmniMind
cp .env.example .env
```

On PowerShell use `Copy-Item .env.example .env`. Replace the local role passwords, `OMNIMIND_BOOTSTRAP_API_KEY`, and `OMNIMIND_API_KEY_PEPPER`; do not reuse production credentials. Then:

```bash
python -m pip install -e ".[dev]"
docker compose up --build -d
```

Compose starts PostgreSQL and Redis, runs migrations with the migration role, then starts the API and ingestion worker. The worker has a separate database role and shares the `omnimind_files` named volume with the API. OpenAPI is at `http://localhost:8000/v1/docs`.

## Run the PostgreSQL test suite

The test suite needs the PostgreSQL roles provisioned by `infrastructure/docker/init-roles.sql`. Start dependencies:

```bash
docker compose up -d postgres redis
```

Set the `OMNIMIND_TEST_*` environment URLs from `.env.example` to target database `omnimind_test`. Apply Alembic to that test database using the migration-role URL, then run:

```bash
pytest
```

For PowerShell, environment overrides use `$env:NAME='value'`. Check that `OMNIMIND_MIGRATION_DATABASE_URL` points to `omnimind_test` before applying migrations. The test API and test role URLs must target the same test database. Do not run tests against a database containing data you need to keep.

If tests skip, check that the URL variables are set before pytest starts. PostgreSQL security tests must run against PostgreSQL; SQLite is not an alternative. The Redis rate-limit test skips if Redis cannot be reached.

## Common failures

- **Database connection refused:** wait for `docker compose ps` to show PostgreSQL healthy and check the published port.
- **Missing roles:** the init script runs only when PostgreSQL first initializes an empty volume. Existing volumes require DBA role provisioning; deleting a volume destroys its data.
- **Alembic role errors:** migrations must use `OMNIMIND_MIGRATION_DATABASE_URL`, not the runtime URL.
- **Bootstrap or key errors:** use distinct development values for bootstrap credential and HMAC pepper; keep them outside source control.
- **Upload stays queued:** check `docker compose ps` and `docker compose logs worker`; jobs persist in PostgreSQL until a worker claims them. Expired worker leases become retryable.

# Docker Compose deployment and security tests

## Local application stack

Copy `.env.example` to `.env`, replace all development passwords, set a bootstrap API credential, and generate a separate `OMNIMIND_API_KEY_PEPPER` with at least 32 random bytes. Then:

```bash
docker compose up --build -d
```

The stack starts:

1. PostgreSQL 16 with pgvector and a fresh-volume role initialization script.
2. Redis for fixed-window request admission.
3. A one-shot Alembic container using `omnimind_migrator`.
4. The API using `omnimind_runtime` plus the restricted `omnimind_bootstrap` connection.

The API container is never given the migration URL. `/ready` checks PostgreSQL and Redis. Compose passwords in `.env` are local-development values; use a secret manager and separate values for hosted deployments. The initialization script only runs on a new PostgreSQL data volume.

## Database roles

The initialization script reads role passwords from the Compose environment. It creates non-superuser roles with `NOBYPASSRLS` and no role/database creation privileges. The migration role owns the public schema and migration-created tables/functions. Runtime and test roles receive table DML grants but no schema creation or ownership. The bootstrap role receives execute permission on only the organization provisioning function after migration.

For production, have a DBA create equivalent principals before applying migrations. Run `alembic upgrade head` as the migration principal in a deployment job or one-shot container. Inject the runtime DSN only into API/worker processes. Inject the bootstrap DSN only into the API process that serves organization creation. Never reuse the database administrator login as runtime.

## PostgreSQL integration test setup

The Compose initializer also creates a dedicated `omnimind_test` database and an `omnimind_test` role. Start only the dependencies:

```bash
docker compose up -d postgres redis
```

Set the `OMNIMIND_TEST_DATABASE_URL`, `OMNIMIND_TEST_BOOTSTRAP_DATABASE_URL`, and `OMNIMIND_TEST_ROLE_DATABASE_URL` variables from `.env`. Apply the migration using the migration-role URL pointed at the test database. For PowerShell:

```powershell
$env:OMNIMIND_MIGRATION_DATABASE_URL = "postgresql+psycopg://omnimind_migrator:$env:OMNIMIND_MIGRATION_PASSWORD@localhost:5432/omnimind_test"
alembic upgrade head
pytest
```

The test URL must use `omnimind_runtime`; bootstrap fixtures use `omnimind_bootstrap`; role assertions connect separately as `omnimind_test`. The integration suite skips with an explicit reason when PostgreSQL URLs are missing. SQLite does not validate RLS.

CI performs these steps with the same Compose PostgreSQL/pgvector and Redis services. A local run against PostgreSQL 18 completed the current suite; the PostgreSQL 16 Docker image has not been executed in environments without Docker.


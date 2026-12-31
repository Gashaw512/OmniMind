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
5. A separate ingestion worker using `omnimind_worker` and the same persistent file volume as the API.

The API container is never given the migration URL. `/ready` checks PostgreSQL and Redis. Compose passwords in `.env` are local-development values; use a secret manager and separate values for hosted deployments. The initialization script only runs on a new PostgreSQL data volume.

## Database roles

The initialization script reads role passwords from the Compose environment. It creates non-superuser roles with `NOBYPASSRLS` and no role/database creation privileges. The migration role owns the public schema and migration-created tables/functions. Runtime and test roles receive only tenant-scoped application grants. The worker role can access tenant documents only with its transaction-local context and can claim durable jobs only through a restricted migration-owned function. The bootstrap role receives execute permission on only the organization provisioning function after migration.

For production, have a DBA create equivalent principals before applying migrations. Run `alembic upgrade head` as the migration principal in a deployment job or one-shot container. Inject the API runtime DSN only into the API, the worker DSN only into the worker, and the bootstrap DSN only into the API process that serves organization creation. Never reuse the database administrator login as runtime.

## PostgreSQL integration test setup

The Compose initializer also creates a dedicated `omnimind_test` database and the runtime, bootstrap, test, and worker roles. Start only the dependencies:

```bash
docker compose up -d postgres redis
```

Set the `OMNIMIND_TEST_DATABASE_URL`, `OMNIMIND_TEST_BOOTSTRAP_DATABASE_URL`, `OMNIMIND_TEST_ROLE_DATABASE_URL`, and `OMNIMIND_TEST_WORKER_DATABASE_URL` variables from `.env`. Apply the migration using the migration-role URL pointed at the test database. For PowerShell:

```powershell
$env:OMNIMIND_MIGRATION_DATABASE_URL = "postgresql+psycopg://omnimind_migrator:$env:OMNIMIND_MIGRATION_PASSWORD@localhost:5432/omnimind_test"
alembic upgrade head
pytest
```

The test URL must use `omnimind_runtime`; bootstrap fixtures use `omnimind_bootstrap`; role assertions and worker tests connect separately as `omnimind_test` and `omnimind_worker`. CI fails if required database URLs or Redis readiness are missing. Local PostgreSQL tests report explicit skips when configuration is absent. SQLite does not validate RLS.

CI performs these steps with the same Compose PostgreSQL/pgvector and Redis services. This working session did not have Docker available, so the PostgreSQL 16 Compose image and full stack have not been verified locally. Run `docker compose up --build --wait -d`, then `pytest`, to verify the deployment on a machine with Docker; the API and worker share the named object-storage volume.


# Development setup

## Prerequisites

- Python 3.12 or later
- Docker Compose v2 (recommended for PostgreSQL and Redis)
- Git

On Ubuntu, check `python3.12 --version` before creating the environment. `python3` may resolve to an older system interpreter; the project requires Python 3.12 or later. If Python 3.12 is not installed, install it and the matching `venv` support for your Ubuntu release first.

If you already activated a `.venv` created with Python 3.10 or another older version, deactivate it and replace that generated environment before continuing. A virtual environment keeps the Python version it was created with; activating it does not upgrade it.

## Clone, configure, and run

```bash
git clone https://github.com/Gashaw512/OmniMind.git
cd OmniMind
cp .env.example .env
# Edit .env and replace all placeholder passwords and both random secret values.
python3.12 -m venv .venv
. .venv/bin/activate
python --version  # Confirm the active environment uses Python 3.12 or later.
python -m pip install -e '.[dev]'
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build --wait -d
```

The development overlay publishes PostgreSQL and Redis on loopback for host-run tests and tools. Containers still connect over the Compose network using the `postgres` and `redis` service names. Compose starts PostgreSQL 16, Redis 7, migrations, the API, and the separate worker. Confirm `http://localhost:8000/v1/ready` returns `{"status":"ready"}` and open `http://localhost:8000/v1/docs`. The pinned Compose database and Redis integration have not yet been verified together. For an end-to-end document upload and keyword search, follow the [quickstart](../getting-started/quickstart.md).

On PowerShell, create the environment with `py -3.12 -m venv .venv`, activate it with `.venv\Scripts\Activate.ps1`, and confirm `python --version` reports Python 3.12 or later. Use `Copy-Item .env.example .env` and the same `python -m pip install` and Compose commands. Docker Compose reads `.env` itself; host-run Python commands need variables in the PowerShell process. A simple loader for this plain `KEY=value` example file is:

```powershell
Get-Content .env | ForEach-Object {
    if ($_ -match '^\s*([^#=]+?)\s*=(.*)$') {
        [Environment]::SetEnvironmentVariable($Matches[1].Trim(), $Matches[2].Trim(), 'Process')
    }
}
```

Do not print the resulting environment or commit `.env`.

Optional end-user token verification uses the server-only `OMNIMIND_USER_IDENTITY_PROVIDERS` setting. Leave it as `[]` when no provider is configured. See [verified user identity](../security/user-identity.md) for the provider format, HTTPS requirements, and trusted user-link command. The [identity demo](../guides/identity-demo.md) shows the development-only HTTP exception and a fixed Keycloak issuer; this exception is not enabled by the base Compose configuration or production defaults. Identity does not enable user-level document permissions.

## Run the PostgreSQL integration suite

The suite connects with distinct runtime, bootstrap, test, worker, and migration principals. It must use the `omnimind_test` database. First initialize the Compose database and Redis:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d postgres redis
```

Load `.env` into the Bash process (`set -a; . ./.env; set +a`) or use the PowerShell loader above. In Bash, point migration to the test database and use test URLs for API and bootstrap connections:

```bash
export OMNIMIND_MIGRATION_DATABASE_URL="${OMNIMIND_MIGRATION_DATABASE_URL%/omnimind}/omnimind_test"
alembic upgrade head
export OMNIMIND_DATABASE_URL="$OMNIMIND_TEST_DATABASE_URL"
export OMNIMIND_BOOTSTRAP_DATABASE_URL="$OMNIMIND_TEST_BOOTSTRAP_DATABASE_URL"
export OMNIMIND_WORKER_DATABASE_URL="$OMNIMIND_TEST_WORKER_DATABASE_URL"
pytest
```

PowerShell after loading `.env`:

```powershell
$env:OMNIMIND_MIGRATION_DATABASE_URL = $env:OMNIMIND_MIGRATION_DATABASE_URL -replace '/omnimind$', '/omnimind_test'
alembic upgrade head
$env:OMNIMIND_DATABASE_URL = $env:OMNIMIND_TEST_DATABASE_URL
$env:OMNIMIND_BOOTSTRAP_DATABASE_URL = $env:OMNIMIND_TEST_BOOTSTRAP_DATABASE_URL
$env:OMNIMIND_WORKER_DATABASE_URL = $env:OMNIMIND_TEST_WORKER_DATABASE_URL
pytest
```

Do not point these commands at a database containing data you need to preserve. The PostgreSQL tests validate RLS, database privileges, foreign keys, connection reuse, document versions, and worker processing; SQLite is not a substitute. The Redis rate-limit test skips locally if Redis is unavailable and fails in CI.

## Common failures

- **`/ready` returns 503:** check `docker compose ps`, PostgreSQL/Redis health, and API logs.
- **Missing database roles:** the init script runs only for a new PostgreSQL volume. Ask a DBA to provision roles for an existing database; do not delete a data volume to recreate roles.
- **Alembic permission error:** use the migration URL as the migration process only, not the runtime URL.
- **Host test reaches the development database:** check that `OMNIMIND_DATABASE_URL` and `OMNIMIND_BOOTSTRAP_DATABASE_URL` were switched to their test URLs before pytest.
- **Document remains queued:** check `docker compose logs worker`; job state is in PostgreSQL and a stopped worker can reclaim expired leases after restart.
- **Port already in use:** stop the process using 5432, 6379, or 8000, or change the Compose port mapping and matching host URLs.

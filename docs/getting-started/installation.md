# Installation

## Docker Compose

Requirements: Docker Engine/Desktop with Compose v2. The stack uses the `pgvector/pgvector:pg16` image, Redis 7, the FastAPI container, a one-shot migration container, and a separate ingestion worker.

```bash
cp .env.example .env
# Edit .env: replace role-password placeholders and set long random bootstrap and pepper values.
docker compose up --build --wait -d
curl -fsS http://localhost:8000/v1/ready
```

Compose provisions database roles only when PostgreSQL initializes an empty volume. The migration container runs `alembic upgrade head` as `omnimind_migrator`; the API uses runtime/bootstrap credentials, and the worker uses its own restricted role. The API and worker mount the same `omnimind_files` volume. API docs are at `http://localhost:8000/v1/docs`.

Stop containers and preserve data with `docker compose down`. `docker compose down -v` deletes the PostgreSQL and uploaded-file volumes.

## Run the API and worker from Python

Use Python 3.12 or later. PostgreSQL must already have the roles and databases from `infrastructure/docker/init-roles.sql` or an equivalent DBA setup. Redis is required for normal development request limiting. Run these commands from the repository root:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
set -a
. ./.env
set +a
alembic upgrade head
uvicorn apps.api.main:app --reload
```

Start the worker in a second terminal with the same environment and working directory:

```bash
. .venv/bin/activate
set -a
. ./.env
set +a
python -m apps.worker.main
```

The API and worker must use the same `OMNIMIND_STORAGE_PATH`; the included local filesystem adapter is not an S3 client. For PowerShell, create/activate the virtual environment with `.venv\Scripts\Activate.ps1`, then set the required `OMNIMIND_*` environment variables from `.env` in that process before running Alembic, Uvicorn, or the worker.

## Required configuration

| Variable | Used by | Purpose |
| --- | --- | --- |
| `OMNIMIND_DATABASE_URL` | API | Runtime PostgreSQL connection |
| `OMNIMIND_BOOTSTRAP_DATABASE_URL` | API | Restricted organization-bootstrap connection |
| `OMNIMIND_MIGRATION_DATABASE_URL` | Alembic/migration job | Schema owner connection; never give it to the API |
| `OMNIMIND_WORKER_DATABASE_URL` | Worker | Restricted job and document processing connection |
| `OMNIMIND_BOOTSTRAP_API_KEY` | API | Protects organization creation endpoint |
| `OMNIMIND_API_KEY_PEPPER` | API | HMAC key material for API-key digests; at least 32 random bytes |
| `OMNIMIND_REDIS_URL` | API | Rate limiting and readiness |
| `OMNIMIND_STORAGE_PATH` | API and worker | Shared original-file storage path |

The `.env.example` also contains test database URLs, upload limit, rate-limit values, and job retry/lease settings. Treat example values as placeholders; use a secret manager outside local development.

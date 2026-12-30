# OmniMind

**One platform. Any organization. Any knowledge domain. Any application.**

![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)
![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB.svg)
![Version 0.1.0](https://img.shields.io/badge/version-0.1.0-informational.svg)
![CI](https://github.com/omnimind/omnimind/actions/workflows/ci.yml/badge.svg)

OmniMind is an API-first foundation for giving applications secure access to an organization's knowledge. The current implementation establishes organization identity, workspace boundaries, and PostgreSQL tenant enforcement. Knowledge ingestion, retrieval, and grounded answers are planned follow-on milestones.

## Why OmniMind

Organizations need applications to answer questions from internal knowledge without embedding retrieval infrastructure and provider-specific code in every product. OmniMind is designed as a self-hostable modular monolith with explicit tenant ownership, a stable API boundary, and provider adapters added behind interfaces as the platform grows.

## Status

| Area | State |
| --- | --- |
| Organization bootstrap, membership, and workspaces | Implemented |
| Scoped API keys, HMAC storage, expiry, revocation, rotation, and audit | Implemented and PostgreSQL integration tested |
| RLS and composite tenant foreign keys | Implemented; local PostgreSQL 18 tests pass |
| Runtime, bootstrap, migration, and test roles | Implemented; role checks pass on local PostgreSQL |
| Redis rate limiting, request IDs, stable errors, readiness | Implemented; Redis-backed test is in CI |
| Docker Compose PostgreSQL 16/pgvector deployment | Configured; not executed in this environment |
| Document ingestion, retrieval, assistants, citations, and SDKs | Planned |

See the [tenancy security review](docs/security/TENANCY_SECURITY_REVIEW.md) for controls, evidence, and remaining verification.

## Architecture

The API and worker direction remains a modular monolith. Alembic runs as a one-shot process using the migration role; the API uses separate runtime and narrowly privileged bootstrap connections.

```mermaid
flowchart LR
  Client[Organization application] -->|HTTPS /v1| API[FastAPI API]
  API -->|runtime role| PG[(PostgreSQL + forced RLS)]
  API -->|bootstrap role: one function| Provision[Atomic organization provisioning]
  Migrate[One-shot Alembic job] -->|migration role| PG
  API --> Redis[(Redis rate limiter)]
```

For tenant-owned queries, the API binds the verified API-key ID and its HMAC digest with PostgreSQL transaction-local settings. RLS resolves the organization from that active key; a client-supplied organization ID is never the database tenant context.

See [architecture overview](docs/architecture/overview.md), [security architecture](docs/architecture/security.md), and the [data model](docs/architecture/data-model.md).

## Quick start

Requirements: Python 3.12+, Docker Compose, and a local shell.

```bash
cp .env.example .env
```

Replace every `replace-...` password or secret in `.env`. Use independent random passwords for all database roles, a bootstrap API credential, and an API-key pepper of at least 32 random bytes. Then start the stack:

```bash
docker compose up --build -d
```

Compose starts PostgreSQL with pgvector, Redis, runs Alembic as `omnimind_migrator`, then starts the API as `omnimind_runtime`. Organization creation uses a separate `omnimind_bootstrap` DB connection. OpenAPI is at `http://localhost:8000/v1/docs`.

The initial database role script runs only when PostgreSQL initializes a fresh data volume. Changing role passwords in `.env` does not change credentials in an existing volume; rotate those roles through an administrative procedure.

## Create an organization and workspace

Organization creation uses the server-side bootstrap credential and the database's restricted provisioning function. The response includes an API key secret once. Store it in a secret manager.

```bash
curl -X POST http://localhost:8000/v1/organizations \
  -H 'Content-Type: application/json' \
  -H "X-OmniMind-Bootstrap-Key: $OMNIMIND_BOOTSTRAP_API_KEY" \
  -d '{"name":"Acme","slug":"acme","owner_email":"admin@example.com","owner_name":"Admin"}'
```

Use the returned `api_key` as a Bearer credential:

```bash
curl -X POST http://localhost:8000/v1/workspaces \
  -H 'Authorization: Bearer omni_v1_…' -H 'Content-Type: application/json' \
  -d '{"name":"Operations","slug":"operations"}'
```

The organization key has an initial 90-day expiry. API keys can be created with a subset of the caller's scopes, listed, revoked, and rotated through `/v1/api-keys`. A secret is returned only on create or rotate.

## Current API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/v1/health` | Process health |
| `GET` | `/v1/ready` | PostgreSQL and Redis readiness |
| `POST` | `/v1/organizations` | Bootstrap an organization and owner key |
| `GET` | `/v1/organizations`, `/v1/organizations/{id}` | Read the authenticated organization |
| `POST`, `GET` | `/v1/workspaces` | Create and list accessible workspaces |
| `GET` | `/v1/workspaces/{id}` | Read an accessible workspace |
| `POST`, `GET` | `/v1/api-keys` | Create and list keys within caller scope |
| `POST` | `/v1/api-keys/{id}/rotate` | Atomically revoke and replace a key |
| `DELETE` | `/v1/api-keys/{id}` | Revoke a key |

All errors use an `{ "error": {"code", "message"}, "request_id" }` envelope. Responses include `X-Request-ID`.

## Security model

- PostgreSQL roles are separate: migration owns objects, runtime has scoped DML without schema ownership or `BYPASSRLS`, bootstrap can execute only the atomic organization provisioning function, and test has non-owner test grants.
- RLS is enabled and forced on organizations, users, memberships, workspaces, API keys, and audit events.
- RLS derives tenant identity from a verified active key ID plus HMAC digest. Missing or forged tenant settings return no tenant.
- Composite foreign keys prevent memberships, workspace-scoped keys, and audit actors from crossing organizations.
- API secrets are 256-bit random values. PostgreSQL stores keyed HMAC-SHA-256 digests, never plaintext secrets. Do not log SQL parameters for authentication statements.
- Redis backs request rate limiting. In development only, a process-local fallback is used if Redis is unavailable; non-development environments fail admission with 503.

Read [docs/security/TENANCY_SECURITY_REVIEW.md](docs/security/TENANCY_SECURITY_REVIEW.md) for tested and unverified controls. This repository is not represented as production-ready.

## PostgreSQL security tests

The tenancy suite uses PostgreSQL, not SQLite. CI provisions the Compose PostgreSQL/pgvector image and Redis, migrates the dedicated `omnimind_test` database as the migration role, and executes tests through runtime/bootstrap/test roles.

For a local test run with Docker:

```bash
docker compose up -d postgres redis
```

Configure the `OMNIMIND_TEST_*` URLs in `.env`, then run Alembic against the test database using the migration URL and execute:

```bash
pytest
```

If PostgreSQL variables are absent, PostgreSQL tests are skipped with a reason. A successful SQLite run is not evidence of RLS behavior. The test suite covers organization, workspace, membership and user isolation; update and delete filtering; bootstrap restrictions; API-key expiry/revocation/rotation; runtime role restrictions; composite foreign keys; pooled connection reuse; rollback and nested transaction behavior.

## Repository layout

```text
apps/api/                 FastAPI routes and request handling
packages/core/            Settings, database session context, rate limiting
packages/identity/        Tenant models, API-key lifecycle, public schemas
migrations/               Alembic revisions and RLS/function definitions
infrastructure/docker/    Local PostgreSQL role provisioning
tests/integration/        PostgreSQL security tests
docs/                     Architecture, API, deployment, and security docs
```

## Development

```bash
python -m pip install -e ".[dev]"
ruff format .
ruff check .
mypy apps packages
pytest
```

Read [development setup](docs/development/setup.md), [testing](docs/development/testing.md), and [contributing guidance](CONTRIBUTING.md).

## Roadmap

The [roadmap](docs/roadmap/ROADMAP.md) and [implementation plan](docs/roadmap/IMPLEMENTATION_PLAN.md) distinguish implementation from verification. The next product milestone adds safe document ingestion after the tenancy/security milestone's Docker image verification completes.

## License and support

OmniMind is licensed under the [MIT License](LICENSE). For security reports, follow [SECURITY.md](SECURITY.md).


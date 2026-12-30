# OmniMind

**One platform. Any organization. Any knowledge domain. Any application.**

![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)
![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB.svg)
![Version 0.1.0](https://img.shields.io/badge/version-0.1.0-informational.svg)
![CI](https://github.com/omnimind/omnimind/actions/workflows/ci.yml/badge.svg)

OmniMind is an API-first foundation for giving applications secure access to an organization's knowledge. The first implementation milestone establishes tenant identity and workspace boundaries. Knowledge ingestion, retrieval, and grounded answers are planned follow-on milestones and are not implemented yet.

## Why OmniMind

Organizations need applications to answer questions from internal knowledge without embedding retrieval infrastructure and provider-specific code in every product. OmniMind is designed as a self-hostable, modular monolith with a stable API boundary, explicit tenant ownership, and provider adapters added behind interfaces as the platform grows.

## Status

| Area | State |
| --- | --- |
| Organization bootstrap and scoped API keys | Implemented, initial foundation |
| Workspaces and tenant-scoped database access | Implemented, initial foundation |
| PostgreSQL RLS migration | Implemented for organization, membership, workspace tables |
| Document ingestion and retrieval | Planned |
| Assistant runtime, citations, conversations | Planned |
| Python and TypeScript SDKs | Planned |
| Production deployment and operational hardening | Planned |

## Architecture

The first release uses one API process and a PostgreSQL database. Background workers, object storage, retrieval, and model providers will be added when their corresponding vertical slices are implemented.

```mermaid
flowchart LR
  App[Organization application] -->|HTTPS /v1| API[FastAPI API]
  API --> Auth[API key authentication]
  API --> DB[(PostgreSQL + RLS)]
  DB --> Org[Organizations and memberships]
  DB --> WS[Workspaces]
```

```mermaid
sequenceDiagram
  participant Admin
  participant API
  participant DB
  Admin->>API: POST /v1/organizations with bootstrap credential
  API->>DB: Create organization, owner membership, hashed API key
  API-->>Admin: Organization and one-time API key
  Admin->>API: Workspace request with Bearer key
  API->>DB: Resolve key, bind tenant to transaction
  DB-->>API: Tenant-visible workspace data
```

See [architecture overview](docs/architecture/overview.md) and [security model](docs/architecture/security.md).

## Quick start

Requirements: Python 3.12+, Docker Compose, and a local shell.

```bash
cp .env.example .env
```

Set `OMNIMIND_BOOTSTRAP_API_KEY` in `.env` to a long random value, then:

```bash
docker compose up -d
python -m venv .venv
# Activate the virtual environment for your shell, then:
python -m pip install -e ".[dev]"
alembic upgrade head
uvicorn apps.api.main:app --reload
```

OpenAPI is served at `http://localhost:8000/v1/docs`. The included Compose file starts PostgreSQL with pgvector and Redis; the current API slice uses PostgreSQL and does not yet use Redis.

## Create an organization and workspace

Organization creation uses the server-side bootstrap credential. The returned API key is shown once; store it in a secret manager.

```bash
curl -X POST http://localhost:8000/v1/organizations \
  -H 'Content-Type: application/json' \
  -H "X-OmniMind-Bootstrap-Key: $OMNIMIND_BOOTSTRAP_API_KEY" \
  -d '{"name":"Acme","slug":"acme","owner_email":"admin@example.com","owner_name":"Admin"}'
```

Use the returned `api_key` as a Bearer credential:

```bash
curl -X POST http://localhost:8000/v1/workspaces \
  -H 'Authorization: Bearer omni_…' -H 'Content-Type: application/json' \
  -d '{"name":"Operations","slug":"operations"}'
```

The bootstrap credential is an initial setup mechanism, not a user management system. API key rotation, membership administration, and scoped permissions are planned before a production release.

## API example

```http
GET /v1/organizations HTTP/1.1
Host: localhost:8000
Authorization: Bearer omni_…
```

```json
[{"id":"…","name":"Acme","slug":"acme","created_at":"2026-01-01T00:00:00Z"}]
```

Assistant responses and source citations are not available in this milestone.

## Repository layout

```text
apps/api/                 FastAPI application and HTTP routes
packages/core/            Settings and SQLAlchemy session management
packages/identity/        Tenant identity models and API schemas
migrations/               Alembic environment and schema history
tests/                    API tenancy tests
docs/                     Architecture, API, development, deployment, roadmap
```

## Development

```bash
python -m pip install -e ".[dev]"
ruff format .
ruff check .
mypy apps packages
pytest
```

The initial automated test uses SQLite for API behavior and does not exercise PostgreSQL RLS. PostgreSQL integration and adversarial cross-tenant tests are required before claiming production-grade isolation. See [development setup](docs/development/setup.md) and [testing](docs/development/testing.md).

## Roadmap

The implementation plan is organized into testable milestones in [ROADMAP.md](docs/roadmap/ROADMAP.md) and [IMPLEMENTATION_PLAN.md](docs/roadmap/IMPLEMENTATION_PLAN.md). Near-term work adds assistant and knowledge models, safe document ingestion, permission-aware hybrid retrieval, and evidence-backed answers before SDKs and broader deployment targets.

## Contributing and support

Read [contributing guidance](CONTRIBUTING.md). Use GitHub issues for defects and scoped feature proposals once this repository is published. Security reports should follow [SECURITY.md](SECURITY.md).

## License

OmniMind is licensed under the [MIT License](LICENSE).


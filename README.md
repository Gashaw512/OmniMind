# OmniMind

**Open intelligence infrastructure for developers.**

*One platform. Any organization. Any knowledge. Any AI.*

[![MIT License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB.svg)](https://www.python.org/)
[![CI](https://github.com/Gashaw512/OmniMind/actions/workflows/ci.yml/badge.svg)](https://github.com/Gashaw512/OmniMind/actions/workflows/ci.yml)

OmniMind is an open-source, API-first foundation for connecting existing applications to organization-owned knowledge. It provides the first parts of that workflow—tenant-scoped document ingestion, background processing, and keyword search—so an application can keep its own interface, business rules, and user identity system.

The current API authenticates organization or workspace integrations with scoped API keys. It does **not** enforce end-user, group, or document-level permissions. Until trusted authorization context is implemented, integrating applications must enforce their users’ permissions in their own backend and must not treat an OmniMind API key as proof of a user’s access.

## Project status

| Status | What it means today |
| --- | --- |
| **Implemented; locally integration-tested** | Organizations and workspaces, scoped API keys, PostgreSQL row-level security (RLS), knowledge bases, versioned document uploads, a durable PostgreSQL job store and worker, and PostgreSQL full-text keyword search with source metadata. |
| **Configured; deployment verification pending** | Docker Compose configures PostgreSQL 16, Redis, migrations, API, worker, and shared file storage. The latest recorded local suite used PostgreSQL 18.1: 25 passed and one Redis-dependent test skipped. The Compose stack and remote GitHub Actions run remain unverified. |
| **Planned** | Trusted end-user and resource authorization, external connectors, embeddings and semantic/hybrid retrieval, assistants, model integrations, and SDKs. |
| **Proposed** | Agent execution and related orchestration, after the authorization and retrieval foundations are established. |

The Python package metadata is version `0.1.0`; this checkout has no release tag and is pre-release. See the [roadmap](docs/roadmap/ROADMAP.md) for sequencing and the [security review](docs/security/TENANCY_SECURITY_REVIEW.md) for verification limits.

## Current architecture

```mermaid
flowchart LR
  App[Existing application backend] -->|scoped Bearer key| API[FastAPI REST API]
  API -->|tenant context and RLS| DB[(PostgreSQL)]
  API -->|store original| Files[Shared local file volume]
  API -->|version and job in one transaction| DB
  Worker[Ingestion worker] -->|claim job and process in tenant context| DB
  Worker --> Files
  API -->|keyword search| DB
  API --> Redis[Redis rate limiter]
```

The API and worker are processes in one modular monolith. Uploads create a document version and durable job in PostgreSQL; the worker extracts and chunks the file before publishing the processed version. Search returns matching chunks and source metadata. It does not generate answers or citations. See the [architecture overview](docs/architecture/overview.md) for current data flows and planned extension points.

The ingestion API supports PDF, DOCX, TXT, Markdown, CSV, and XLSX files. Parser test coverage varies by format; see the [document behavior and limits](docs/knowledge-sources/documents.md).

## Run locally

Requires Python 3.12+ and Docker Compose v2. Copy the environment example, replace its placeholder passwords, set a strong random bootstrap API key, and set an API-key pepper with at least 32 random bytes. Then start the configured stack:

```bash
cp .env.example .env
# Edit .env before starting the services.
docker compose up --build --wait -d
curl -fsS http://localhost:8000/v1/ready
```

The migration service runs Alembic before the API and worker start. Check readiness at `http://localhost:8000/v1/ready`; open Swagger UI at `http://localhost:8000/v1/docs`. The pinned PostgreSQL 16 Compose deployment has not yet been verified. For organization bootstrap, scoped-key creation, sample upload, processing status, and the first search, follow the [document-to-search quickstart](docs/getting-started/quickstart.md). On Windows, use WSL or follow the [development setup guide](docs/development/setup.md).

## API and development

The versioned API is under `/v1`; its schema is available at `/v1/openapi.json`. Current routes cover organizations, workspaces, API-key lifecycle, knowledge bases, documents, and keyword retrieval. There are no Python or TypeScript SDKs yet.

The backend uses FastAPI, Pydantic, SQLAlchemy 2, Alembic, PostgreSQL, and Redis for rate limiting. Document originals use the local filesystem adapter and a shared Compose volume. The worker runs separately; there is no frontend or external connector in the current repository.

```text
apps/api/          FastAPI application and routes
apps/worker/       Durable ingestion worker
packages/core/     Settings, database context, and rate limiting
packages/identity/ Tenant, key, knowledge models, and schemas
packages/knowledge/  Extraction, chunking, and local file storage
migrations/        Alembic schema and RLS changes
tests/             Unit and PostgreSQL integration tests
docs/              API, architecture, security, deployment, and project guides
```

Install development dependencies and run the available checks:

```bash
python -m pip install -e ".[dev]"
ruff format --check .
ruff check .
mypy apps packages
pytest
```

PostgreSQL integration tests require the configured database roles and migrations; SQLite does not validate RLS. The Redis rate-limit test skips locally when Redis is unavailable and fails in CI. See [development setup](docs/development/setup.md) and [testing](docs/development/testing.md) for service setup and test database configuration.

## Documentation

- [Installation](docs/getting-started/installation.md) · [Quickstart](docs/getting-started/quickstart.md)
- [API endpoints and scopes](docs/api/endpoints.md) · [OpenAPI in a running instance](http://localhost:8000/v1/docs)
- [Architecture](docs/architecture/overview.md) · [Security](docs/architecture/security.md)
- [Docker deployment](docs/deployment/docker.md) · [Self-hosting](docs/deployment/self-hosted.md)
- [Roadmap](docs/roadmap/ROADMAP.md) · [Contributing](CONTRIBUTING.md)
- [Support](SUPPORT.md) · [Security reporting](SECURITY.md) · [License](LICENSE)

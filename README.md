# OmniMind

**Open intelligence infrastructure for developers.**

*One platform. Any organization. Any knowledge. Any AI.*

[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB.svg)](https://www.python.org/)
[![Release](https://img.shields.io/badge/status-pre--release-informational.svg)](CHANGELOG.md)
[![CI](https://github.com/Gashaw512/OmniMind/actions/workflows/ci.yml/badge.svg)](https://github.com/Gashaw512/OmniMind/actions)

OmniMind gives existing applications an API for organization-owned knowledge. The implemented slice covers organization and workspace boundaries, scoped API keys, document ingestion, durable processing, and PostgreSQL keyword search with source provenance.

Teams otherwise repeat the work of storing, extracting, authorizing, and searching private content inside each application. OmniMind is intended to give existing applications a shared HTTP boundary for that work while leaving their identity, business rules, and user experience in place. Today it covers the identity and first document-search steps; model-backed answers and external sources remain future work.

## Product status

| State | Capabilities |
| --- | --- |
| Implemented; PostgreSQL 18 integration-tested | Organization/workspace tenancy, scoped and expiring API keys, RLS, knowledge bases, versioned document uploads, PostgreSQL-backed worker jobs, keyword search, OpenAPI |
| Configured; deployment verification pending | Docker Compose stack on PostgreSQL 16 and Redis; the local integration run used PostgreSQL 18 and skipped the Redis-specific test |
| Planned | End-user and resource-level authorization context, connectors, semantic/hybrid retrieval, assistants, model gateway, SDKs |

The package metadata is `0.1.0`, but this checkout has no release tag; treat the project as pre-release. See the [roadmap](docs/roadmap/ROADMAP.md) for milestone state and [security review](docs/security/TENANCY_SECURITY_REVIEW.md) for verification limits.

## Architecture

```mermaid
flowchart LR
  App[Existing application] -->|Bearer API key| API[OmniMind REST API]
  API --> DB[(PostgreSQL with RLS)]
  API --> Files[Local object store]
  API -->|transactional version + job| DB
  Worker[Ingestion worker] -->|claim + tenant-scoped processing| DB
  Worker --> Files
  App -->|keyword search| API
```

## Quick start

Requirements: Python 3.12+ and Docker Compose.

```bash
cp .env.example .env
# Set distinct local passwords, a bootstrap key, and an API-key pepper in .env.
docker compose up --build --wait -d
```

OpenAPI is available at `http://localhost:8000/v1/docs`. Follow the [end-to-end quickstart](docs/getting-started/quickstart.md) to bootstrap an organization, create a scoped key, upload a sample policy, wait for the worker, and search it.

## How it works

```mermaid
sequenceDiagram
  participant Client as Existing application
  participant API as OmniMind API
  participant Worker as Ingestion worker
  participant DB as PostgreSQL
  participant Files as Shared file volume
  Client->>API: Upload document (knowledge:write)
  API->>Files: Store original under tenant path
  API->>DB: Save version and durable job atomically
  API-->>Client: 202 + document status
  Worker->>DB: Claim job with a lease
  Worker->>Files: Read original
  Worker->>Worker: Extract, normalize, chunk
  Worker->>DB: Save version chunks and processing status
  Client->>API: Search (search:read)
  API->>DB: Tenant and workspace scoped full-text query
  API-->>Client: Ranked text chunks with document IDs
```

API scopes are checked before route operations, and forced RLS restricts records by organization and optional workspace before retrieval results are returned. Search returns chunks from the successfully published document version. The current API does not accept end-user identity or document ACL context: callers must keep their own user authorization in their backend, and must not treat an organization-wide key as proof of an end user's access. Embeddings, assistant chat, and generated citations are not implemented.

## Stack and repository

| Area | Current implementation |
| --- | --- |
| API and schemas | Python 3.12+, FastAPI, Pydantic |
| Metadata and access control | PostgreSQL, SQLAlchemy 2, Alembic, forced RLS |
| Request admission | Redis-backed rate limiting |
| Document processing | PDF, DOCX, TXT, Markdown, CSV, XLSX extraction and chunking; PostgreSQL-backed retries and immutable uploaded versions |
| Search | PostgreSQL full-text search with a GIN index |
| Local deployment | Docker Compose configures PostgreSQL 16, Redis, API, worker and a shared persistent file volume; full Compose verification remains pending |

```text
apps/api/                 REST API and request handling
packages/core/            Settings, database context, rate limiting
packages/identity/        Tenant, workspace, key, knowledge models and schemas
packages/knowledge/       Extraction, chunking, local object storage
migrations/               Alembic schema and RLS changes
tests/                    Unit and PostgreSQL integration tests
docs/                     API, architecture, deployment, security, community
```

The worker is a separate process inside the modular monolith; there is no frontend. The local filesystem store is the only object-store adapter. Connectors, SDKs, and model providers are not present in the repository.

## Security and self-hosting

Organizations are resolved from verified API keys in transaction-local PostgreSQL context. Runtime and migration database roles are separate, tenant-owned tables use forced RLS, and composite foreign keys enforce tenant relationships. See the [security architecture](docs/architecture/security.md) and [self-hosting guide](docs/deployment/self-hosted.md). The Docker deployment is configured but has not been verified here against its pinned PostgreSQL 16 image.

## Public API

OpenAPI is published by the running API at `/v1/openapi.json` and Swagger UI at `/v1/docs`. The current API covers identity/workspaces, API-key lifecycle, knowledge bases, documents, and keyword retrieval. There are no Python or TypeScript SDKs yet.

## Documentation

- [Installation and local configuration](docs/getting-started/installation.md)
- [Upload and search quickstart](docs/getting-started/quickstart.md)
- [Document ingestion behavior and limits](docs/knowledge-sources/documents.md)
- [API endpoints and scopes](docs/api/endpoints.md)
- [Deployment](docs/deployment/docker.md)
- [Architecture](docs/architecture/overview.md)
- [Security review](docs/security/TENANCY_SECURITY_REVIEW.md)
- [Roadmap](docs/roadmap/ROADMAP.md)
- [Contributing](CONTRIBUTING.md)
- [Project status](docs/project-assessment/PROJECT_STATUS.md)
- [Competitive analysis](docs/strategy/COMPETITIVE_ANALYSIS.md)
- [Ecosystem direction](docs/strategy/ECOSYSTEM_STRATEGY.md)
- [Future GitHub organization migration checklist](docs/strategy/ORGANIZATION_MIGRATION_CHECKLIST.md)
- [Community guide](docs/community/README.md)
- [Community support](SUPPORT.md)
- [Code of conduct](CODE_OF_CONDUCT.md) · [Governance](GOVERNANCE.md)

## Development

```bash
python -m pip install -e ".[dev]"
ruff format .
ruff check .
mypy apps packages
pytest
```

PostgreSQL integration tests require the configured OmniMind roles and migrations. SQLite does not verify RLS behavior. OmniMind is licensed under MIT; security reports follow [SECURITY.md](SECURITY.md).

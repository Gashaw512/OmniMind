# OmniMind

**Open intelligence infrastructure for developers.**

*One platform. Any organization. Any knowledge. Any AI.*

[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB.svg)](https://www.python.org/)
[![Release](https://img.shields.io/badge/status-pre--release-informational.svg)](CHANGELOG.md)
[![CI](https://github.com/Gashaw512/OmniMind/actions/workflows/ci.yml/badge.svg)](https://github.com/Gashaw512/OmniMind/actions)

OmniMind gives organization applications a tenant-isolated API for their own knowledge. The current product slice supports organization/workspace management, scoped API keys, knowledge bases, document upload, extraction, chunking, processing status, and PostgreSQL keyword search with source provenance.

Teams otherwise repeat the work of storing, extracting, authorizing, and searching private content inside each application. OmniMind is intended to give existing applications a shared HTTP boundary for that work while leaving their identity, business rules, and user experience in place. Today it covers the identity and first document-search steps; model-backed answers and external sources remain future work.

## Product status

| Available now | In progress or planned |
| --- | --- |
| PostgreSQL tenant isolation and scoped API keys | Durable/retryable ingestion workers and object storage adapters |
| Knowledge bases and PDF, DOCX, TXT, Markdown, CSV, XLSX upload | Website and read-only database connectors |
| PostgreSQL job queue, retrying worker, immutable document versions, keyword retrieval | Semantic/hybrid retrieval, assistants, model gateway, grounded chat |
| OpenAPI, Docker Compose configuration | Python/TypeScript SDKs and chat widget |

The package metadata is `0.1.0`, but this checkout has no release tag; treat the project as pre-release. Ingestion jobs are committed to PostgreSQL with the document version and processed by a separate worker; Docker verification remains pending. See the [roadmap](docs/roadmap/ROADMAP.md) for milestone state and [security review](docs/security/TENANCY_SECURITY_REVIEW.md) for verification evidence.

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
# Replace role passwords, OMNIMIND_BOOTSTRAP_API_KEY, and OMNIMIND_API_KEY_PEPPER.
docker compose up --build -d
```

OpenAPI is available at `http://localhost:8000/v1/docs`. See the [installation guide](docs/getting-started/installation.md) and [first document quickstart](docs/getting-started/quickstart.md) for organization bootstrap, API key setup, upload, and search.

```bash
curl -X POST http://localhost:8000/v1/knowledge-bases \
  -H "Authorization: Bearer $OMNIMIND_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"name":"Company policies"}'

curl -X POST http://localhost:8000/v1/knowledge-bases/KB_ID/documents \
  -H "Authorization: Bearer $OMNIMIND_API_KEY" \
  -F 'file=@refund-policy.pdf'
```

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

RLS derives API tenant context from the authenticated API key and worker context from the organization on a claimed job. Search returns chunks from the successfully published document version. The current retrieval strategy is PostgreSQL full-text search; answers, embeddings, and assistant chat are not implemented yet.

## Stack and repository

| Area | Current implementation |
| --- | --- |
| API and schemas | Python 3.12+, FastAPI, Pydantic |
| Metadata and access control | PostgreSQL, SQLAlchemy 2, Alembic, forced RLS |
| Request admission | Redis-backed rate limiting |
| Document processing | PDF, DOCX, TXT, Markdown, CSV, XLSX extraction and chunking |
| Search | PostgreSQL full-text search with a GIN index |
| Local deployment | Docker Compose; PostgreSQL, Redis, API, worker and a shared persistent file volume |

```text
apps/api/                 REST API and request handling
packages/core/            Settings, database context, rate limiting
packages/identity/        Tenant, workspace, key, knowledge models and schemas
packages/knowledge/       Extraction, chunking, local object storage
migrations/               Alembic schema and RLS changes
tests/                    Unit and PostgreSQL integration tests
docs/                     API, architecture, deployment, security, community
```

The worker is a separate process inside the modular monolith; there is no frontend. Connectors, SDKs, and model providers are not present in the repository.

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

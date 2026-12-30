# OmniMind

**Open intelligence infrastructure for developers.**

*One platform. Any organization. Any knowledge. Any AI.*

[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB.svg)](https://www.python.org/)
[![Version](https://img.shields.io/badge/version-0.1.0-informational.svg)](CHANGELOG.md)
[![CI](https://github.com/Gashaw512/OmniMind/actions/workflows/ci.yml/badge.svg)](https://github.com/Gashaw512/OmniMind/actions)

OmniMind gives organization applications a tenant-isolated API for their own knowledge. The current product slice supports organization/workspace management, scoped API keys, knowledge bases, document upload, extraction, chunking, processing status, and PostgreSQL keyword search with source provenance.

## Product status

| Available now | In progress or planned |
| --- | --- |
| PostgreSQL tenant isolation and scoped API keys | Durable/retryable ingestion workers and object storage adapters |
| Knowledge bases and PDF, DOCX, TXT, Markdown, CSV, XLSX upload | Website and read-only database connectors |
| Background extraction and chunking, keyword retrieval | Semantic/hybrid retrieval, assistants, model gateway, grounded chat |
| OpenAPI, Docker Compose configuration | Python/TypeScript SDKs and chat widget |

The document worker currently runs as an API background task. It is useful for local integration and small files; it is not a durable queue. See the [roadmap](docs/roadmap/ROADMAP.md) for milestone state and [security review](docs/security/TENANCY_SECURITY_REVIEW.md) for verification evidence.

## Architecture

```mermaid
flowchart LR
  App[Existing application] -->|Bearer API key| API[OmniMind REST API]
  API --> DB[(PostgreSQL with RLS)]
  API --> Files[Local object store]
  API --> Job[Document extraction and chunking]
  Job --> DB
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
  participant DB as PostgreSQL
  Client->>API: Upload document (knowledge:write)
  API->>DB: Save tenant-owned document as queued
  API-->>Client: 202 + document status
  API->>API: Extract, normalize, chunk
  API->>DB: Save chunks and completed status
  Client->>API: Search (search:read)
  API->>DB: Tenant and workspace scoped full-text query
  API-->>Client: Ranked text chunks with document IDs
```

RLS derives tenant context from the authenticated API key. Search results only include completed documents visible to that key. The current retrieval strategy is PostgreSQL full-text search; answers, embeddings, and assistant chat are not implemented yet.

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

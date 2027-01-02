# OmniMind

**Open intelligence infrastructure for developers.**

*One platform. Any organization. Any knowledge. Any AI.*

[![MIT License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB.svg)](https://www.python.org/)
[![CI](https://github.com/Gashaw512/OmniMind/actions/workflows/ci.yml/badge.svg)](https://github.com/Gashaw512/OmniMind/actions/workflows/ci.yml)

OmniMind is an early, pre-release, open-source API-first knowledge service for existing applications. It handles organization-scoped document ingestion and search so application teams can keep their own interface, business rules, and identity system.

## Current capabilities

- Organization and workspace tenancy, scoped API keys, and PostgreSQL row-level security.
- Optional verified end-user identity bound to server-configured issuer, client, organization, and application-key lineage.
- Versioned PDF, DOCX, TXT, Markdown, CSV, and XLSX uploads processed by a separate worker using durable PostgreSQL jobs.
- PostgreSQL full-text keyword search that returns matching chunks and source metadata.

Verified user identity does not yet change document access: end-user, group, and document-level permissions are not enforced. Applications must continue to enforce user permissions in their own backend. Semantic search, generated answers, SDKs, and external connectors are planned; agent execution is proposed. See [user identity configuration](docs/security/user-identity.md) and [project status](docs/project/status.md).

Try the [verified identity demo](docs/guides/identity-demo.md) for a local Keycloak setup that exercises accepted, rejected, disabled, and key-only requests against fake policy documents.

## Architecture

```mermaid
flowchart LR
  App[Existing application backend] -->|scoped API key| API[FastAPI REST API]
  API -->|tenant context and RLS| DB[(PostgreSQL)]
  API --> Files[Shared local file volume]
  API -->|document version and durable job| DB
  Worker[Ingestion worker] -->|claim and process| DB
  Worker --> Files
  API -->|keyword search| DB
  API --> Redis[Rate limiting]
```

The API and worker are processes in one modular monolith. See the [architecture overview](docs/architecture/overview.md) for ingestion and retrieval flows.

## Quickstart

Requires Python 3.12+ and Docker Compose v2. Copy `.env.example` to `.env`, replace the example passwords, and set a strong random bootstrap key and a separate API-key pepper with at least 32 random bytes:

```bash
cp .env.example .env
# Edit .env before starting the stack.
docker compose up --build --wait -d
curl -fsS http://localhost:8000/v1/ready
```

OpenAPI is available at `http://localhost:8000/v1/docs`. The pinned PostgreSQL 16/Redis Compose deployment is configured but not yet verified. Follow the [first document search](docs/getting-started/quickstart.md) for organization setup, upload, processing status, and retrieval. Windows users can use WSL or the [development setup guide](docs/development/setup.md).

## Documentation and development

- **Documentation website:** [OmniMind on GitHub Pages](https://Gashaw512.github.io/OmniMind/) — the workflow is configured; the repository owner must enable Pages with GitHub Actions before the first deployment. See the [site setup](docs/development/docs-site.md).
- [API reference](docs/api/reference.md) · [Security model](docs/security/model.md) · [Roadmap](docs/project/roadmap.md)
- [Installation](docs/getting-started/installation.md) · [Contributing](CONTRIBUTING.md) · [Support](SUPPORT.md)

The backend uses FastAPI, Pydantic, SQLAlchemy 2, Alembic, PostgreSQL, and Redis for rate limiting. Install development dependencies and run checks with the commands in [development setup](docs/development/setup.md). OmniMind is licensed under [MIT](LICENSE).

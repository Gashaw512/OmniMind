# OmniMind project status

**Assessed:** 2026-12-31
**Repository:** [`Gashaw512/OmniMind`](https://github.com/Gashaw512/OmniMind)  
**Revision inspected:** `c3092d4` (`fix(ingestion): resolve PostgreSQL permissions and workspace FK issues`)

## What it does today

OmniMind is a Python/FastAPI API and worker backed by PostgreSQL and Redis. It bootstraps organizations, creates workspaces and scoped API keys, stores knowledge bases and document revisions, processes supported files through durable PostgreSQL jobs, and returns PostgreSQL full-text matches with document/chunk provenance.

This is an API and document-retrieval foundation, not a company assistant platform yet. It has no end-user authentication, external identity integration, group or document ACL enforcement, connector sync, embeddings, semantic search, assistant API, LLM gateway, generated answer, or citation-validation service.

## Capability status

| Capability | State | Evidence and limits |
| --- | --- | --- |
| Organizations, workspaces, API keys | Implemented and PostgreSQL-tested | Bootstrap, scoped keys, expiry, revocation, rotation, and audit behavior. User sign-in and membership administration are absent. |
| Tenant database controls | Implemented and PostgreSQL-tested | Separate roles, forced RLS, transaction-local key/worker context, and composite tenant FKs. Full suite used PostgreSQL 18.1. The exact PostgreSQL 16 Compose image still needs CI verification. |
| Rate limiting and readiness | Implemented; partial infrastructure verification | Redis-backed fixed-window limiter and readiness checks. Redis was unavailable in the latest local suite, so one Redis-dependent test skipped. |
| Knowledge bases and uploads | Implemented and PostgreSQL-tested | Supported PDF, DOCX, TXT, Markdown, CSV, and XLSX uploads; status, replacement, reindex, version history, and deletion. Lists are not paginated. |
| Durable ingestion | Implemented and PostgreSQL-tested | PostgreSQL jobs, separate worker, leases, bounded retries, recovery, version-specific chunks. The same PostgreSQL test suite exercises the worker role. |
| File storage | Implemented for local/self-hosted development | Local filesystem adapter with tenant-prefixed opaque paths and a shared Compose volume. No S3 adapter, object encryption, or reconciliation process. |
| Keyword search | Implemented and PostgreSQL-tested | Full-text search over completed chunks from the current successful document version; returns provenance and matched text. |
| End-user authorization | Not implemented | Search understands API-key scope plus organization/optional workspace boundaries, not host users, groups, or document ACLs. |
| Connectors, embeddings, assistant and model APIs | Planned | No connector, vector/embedding, assistant/conversation, provider, or chat implementation exists. |
| CI and deployment | Configured; remote run not observed in this assessment | CI provisions PostgreSQL/Redis, runs migrations and tests. Local Docker Compose build/start and the pinned PostgreSQL 16 image were not verified here. |

## Verification boundary

The latest local full-suite run against an isolated PostgreSQL 18.1 cluster initialized with the repository role script and migrations reported **25 passed, 1 skipped**. The skip is the Redis-dependent rate-limit test. Ruff format, Ruff lint, MyPy, `pip check`, and `git diff --check` passed in the same implementation session. This is not evidence that the PostgreSQL 16 Compose image or remote GitHub Actions run passed.

The repository is pre-release. The local filesystem adapter, small unpaginated APIs, IP-based rate limiter, and missing user-level authorization prevent a production-readiness claim.

## Product focus

The current useful slice is organization/workspace-scoped document ingestion and evidence retrieval for a backend integration. The next security capability should let an existing identity system pass trusted, verifiable user/group/resource authorization context so OmniMind can filter before returning evidence. Do not describe current organization-level RLS as document-level permission awareness.

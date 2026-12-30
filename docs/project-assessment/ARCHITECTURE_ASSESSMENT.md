# Architecture assessment

## Current design

The repository is a single Python monorepo and a modular monolith: FastAPI, SQLAlchemy 2, Alembic, PostgreSQL, Redis, and a local development file store. One API process handles HTTP and in-process document jobs. Migrations run with a distinct database role. This is an appropriate starting point for a small team; extracting services now would add deployment and consistency costs without a measured scaling need.

Tenant context is bound transaction-locally from a verified API-key ID and HMAC digest. Forced RLS is configured for current tenant tables, while composite foreign keys prevent cross-tenant relationships. The knowledge migration applies RLS to knowledge bases, documents, and chunks. The currently observed PostgreSQL suite exercises RLS and the new upload/search path.

## Strengths

- Public HTTP API is the product boundary; no frontend is required to use it.
- PostgreSQL owns tenant policy and metadata, avoiding app-only tenant filters.
- Runtime, bootstrap, migration, and test roles are separated.
- API key secrets are high entropy, HMAC-protected at rest, scoped, expiring, revocable, and rotatable.
- Knowledge models use organization ownership and database constraints.
- Search returns the underlying evidence chunk and document ID rather than claiming to produce an answer.
- The new extraction dependencies are confined to supported document formats; no agent framework is in the core path.

## Architecture gaps and risks

1. **The API router owns too much.** Authentication, persistence, storage, and job coordination are in `apps/api/routes.py`. Extract a small `KnowledgeService`/ingestion boundary when adding a durable worker, not as a broad rewrite now.
2. **Jobs are not durable.** `BackgroundTasks` runs in the API process; restart or deployment can lose queued work. Introduce a job table and worker only when it is a complete vertical slice with idempotency, retry state, and a local test path. Redis/Celery is not automatically the answer; a PostgreSQL outbox/queue may reduce infrastructure at this stage.
3. **File storage is not production object storage.** Local file paths are organization-prefixed, but object encryption, S3/MinIO support, cleanup reconciliation, backups, and retention are absent.
4. **The document model is not versioned.** A checksum prevents exact duplicate bytes in one knowledge base, but there is no `DocumentVersion` history or source-sync record.
5. **Retrieval is only lexical.** A full-text GIN index is present; embedding generation, vector dimension/model isolation, semantic retrieval, hybrid fusion, reranking, and relevance evaluation are absent. The pgvector image does not mean pgvector is used by the code.
6. **Provider and assistant boundaries do not exist yet.** Avoid choosing LangGraph until there is stateful orchestration that needs it. A small interface around chat/embedding providers is sufficient for the first model-backed assistant.
7. **API contracts are small and unpaginated.** Add cursor pagination before collections become operationally large. Add idempotency keys for uploads and source sync when durable jobs are available.
8. **Observability is basic.** Logs carry request IDs and rate limiting is present, but there are no metrics, traces, ingestion duration/error dashboards, or operational SLOs.
9. **Identity is API-key based.** User rows and memberships are created at bootstrap, but there is no user sign-in, membership administration, or end-user authorization context from an integrating application.

## Repository boundaries

Keep the monorepo. Current modules share the same migration history, tenancy policy, API contracts, and release cadence. Put Python and TypeScript SDKs in `sdks/python` and `sdks/typescript` if/when implemented, and keep examples under `examples/`. Extract a connector into a separate repository only after it has an independent maintainer, stable interface, and release lifecycle. Do not create empty package directories for planned modules.

## Immediate engineering advice

- Fix docs when they drift from code; this assessment corrected the stale architecture overview and module table.
- Add fixtures for real PDF/DOCX text extraction and malformed-file cases.
- Promote test setup to a one-command documented path, then observe CI on the pinned PostgreSQL image.
- Before semantic search, define an embedding profile (provider, model, dimension, normalization) and enforce index compatibility in the schema.
- Before model-backed chat, test authorization-before-context, unbound knowledge-base denial, prompt-injection containment, and citations that exactly map to returned retrieval evidence.

# Implementation plan

Each milestone is issue-ready. Keep work in the modular monolith until a measured operational need justifies extraction.

## M0 — Repository foundation (complete)

- **Objective:** make a reproducible Python API repository.
- **Tasks:** package metadata, settings, CI, license, contribution and security guidance.
- **Dependencies:** none.
- **Deliverables:** installable package, CI workflow, local service configuration.
- **Acceptance:** clean install, documented setup, CI runs format/lint/type/test stages.
- **Tests required:** package import and CI checks.

## M1 — Identity, tenancy, and database security (in progress)

- **Objective:** establish tenant isolation enforced by PostgreSQL and independently restricted database roles.
- **Tasks:** separate migrator/runtime/bootstrap/test roles; tenant RLS on all current tenant tables; composite tenant foreign keys; HMAC API keys with scopes, expiry, revoke, and rotate; request IDs, stable errors, readiness, Redis rate limits; PostgreSQL security integration suite.
- **Dependencies:** M0.
- **Deliverables:** secured organization/workspace/API-key REST endpoints, forced RLS migration, database role setup, documented Docker test stack.
- **Acceptance:** runtime role cannot own/bypass/alter RLS; tenant identity comes from a valid active key; bootstrap cannot directly read tenant tables; composite keys reject cross-tenant references; request and transaction cleanup cannot leak tenant context.
- **Tests required:** PostgreSQL runtime/bootstrap/test role tests, cross-tenant read/update/delete tests, key expiry/revocation/rotation, migration privilege tests, pool reuse and rollback tests, Redis rate-limit tests.
- **Current evidence:** 14 PostgreSQL security tests passed locally on PostgreSQL 18. Docker is unavailable here, so the Compose PostgreSQL 16/pgvector and Redis run remains unverified. CI is configured to run it.

## M2 — Knowledge and ingestion (in progress)

- **Objective:** ingest versioned PDF, DOCX, TXT, and Markdown safely.
- **Tasks:** tenant-scoped storage, validation, extraction, normalization, chunking, configurable embeddings, retryable idempotent jobs, status and errors.
- **Dependencies:** M1, object storage and worker decisions.
- **Deliverables:** knowledge-base CRUD, PDF/DOCX/TXT/Markdown/CSV/XLSX upload, extraction, chunking, status, reindex/delete, and tenant-scoped keyword search.
- **Current implementation:** PostgreSQL-backed ingestion jobs with a separate polling worker, leases, bounded retry backoff, immutable uploaded revisions, and version-specific chunks. Docker and worker-role integration verification remain pending.
- **Acceptance:** duplicate requests are idempotent, failed stages are observable and retryable, stored paths carry tenant ownership.
- **Tests required:** malicious files, parser limits, retry behavior, tenant path isolation, version history.

## M3 — Retrieval and intelligence (in progress: keyword path only)

- **Objective:** produce evidence-backed answers from authorized sources.
- **Tasks:** dimension-safe vector indexes, PostgreSQL full-text search, hybrid retrieval, filters, reranker interface, context assembly, citation validation, abstention.
- **Dependencies:** M2 and provider gateway.
- **Deliverables:** retrieval API and grounded answer service.
- **Current implementation:** keyword search over completed document chunks with a GIN index and document provenance. Semantic retrieval, model generation, answer citations, and abstention remain planned.
- **Acceptance:** authorization precedes model context construction; citations map only to retrieved evidence; insufficient evidence abstains.
- **Tests required:** retrieval evaluation, prompt injection documents, permission filtering, citation validation.

## M4 — Assistants and conversations (planned)

- **Objective:** expose configured intelligence through stable assistant and conversation APIs.
- **Tasks:** assistant versions, knowledge bindings, message history, streaming SSE, audit records, idempotent requests.
- **Dependencies:** M3.
- **Deliverables:** assistant management, chat and conversation endpoints.
- **Acceptance:** published versions are immutable; unbound knowledge cannot be retrieved.
- **Tests required:** API contract, conversation consistency, authorization and streaming tests.

## M5 — SDKs and 0.1 release (planned)

- **Objective:** give application developers typed clients and a reliable release path.
- **Tasks:** Python and TypeScript SDKs, pagination, timeouts, errors, streaming, examples, release automation, security review.
- **Dependencies:** stable API contracts from M4.
- **Deliverables:** `omnimind`, `@omnimind/sdk`, docs, release artifacts.
- **Acceptance:** SDK integration tests pass against API contract; docs match OpenAPI.
- **Tests required:** SDK unit and integration tests, full tenant security suite, deployment smoke tests.

## Issue-ready follow-up tasks

1. Run the CI workflow with Docker to verify the pinned pgvector/PostgreSQL 16 image and Redis service.
2. Add a production DBA runbook for role provisioning, credential rotation, and migration job deployment.
3. Add membership administration and user authentication only after a clear identity lifecycle is designed.
4. Replace in-process document background tasks with durable retryable jobs and add document-version history.
5. Add source bindings, semantic/hybrid retrieval, assistants, and model-provider adapters after the document slice is stable.


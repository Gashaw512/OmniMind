# Implementation plan

Each milestone is issue-ready. Keep work in the modular monolith until a measured operational need justifies extraction.

## M0 — Repository foundation (complete)

- **Objective:** make a reproducible Python API repository.
- **Tasks:** package metadata, settings, CI, license, contribution and security guidance.
- **Dependencies:** none.
- **Deliverables:** installable package, CI workflow, local service configuration.
- **Acceptance:** clean install, documented setup, CI runs format/lint/type/test stages.
- **Tests required:** package import and CI checks.

## M1 — Identity and tenancy (in progress)

- **Objective:** provision an organization and isolate its initial resources.
- **Tasks:** UUID models, Alembic migration, bootstrap key, API-key hashing, tenant-bound workspaces, PostgreSQL RLS.
- **Dependencies:** M0.
- **Deliverables:** organization and workspace REST endpoints.
- **Acceptance:** credentials cannot read another organization's resources; transaction tenant context is cleared by transaction end.
- **Tests required:** API cross-tenant tests, PostgreSQL RLS tests, migration upgrade/downgrade tests, connection-pool context reuse tests.

## M2 — Knowledge and ingestion (planned)

- **Objective:** ingest versioned PDF, DOCX, TXT, and Markdown safely.
- **Tasks:** tenant-scoped storage, validation, extraction, normalization, chunking, configurable embeddings, retryable idempotent jobs, status and errors.
- **Dependencies:** M1, object storage and worker decisions.
- **Deliverables:** knowledge base, source, document, version, chunk, and embedding APIs/models.
- **Acceptance:** duplicate requests are idempotent, failed stages are observable and retryable, stored paths carry tenant ownership.
- **Tests required:** malicious files, parser limits, retry behavior, tenant path isolation, version history.

## M3 — Retrieval and intelligence (planned)

- **Objective:** produce evidence-backed answers from authorized sources.
- **Tasks:** dimension-safe vector indexes, PostgreSQL full-text search, hybrid retrieval, filters, reranker interface, context assembly, citation validation, abstention.
- **Dependencies:** M2 and provider gateway.
- **Deliverables:** retrieval API and grounded answer service.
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

1. Add PostgreSQL integration fixtures and prove RLS denies cross-tenant reads, writes, and pooled-connection context leakage.
2. Separate migration and runtime PostgreSQL roles; remove broad organization insertion from the runtime role.
3. Add API key scopes, revocation endpoint, and one-time credential delivery tests.
4. Add request IDs, stable error schemas, pagination, and rate limiting.
5. Implement knowledge base and versioned document schema, then safe ingestion worker stages.


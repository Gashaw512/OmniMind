# Implementation plan

Each milestone is an outcome, not a date. Keep work in the modular monolith while packages share migrations, tenancy policy, and API contracts.

## M0 — Repository foundation (complete)

- **Objective:** make a reproducible Python API repository.
- **Tasks:** package metadata, settings, CI, license, contribution guidance, and local service configuration.
- **Dependencies:** none.
- **Deliverables:** installable package, CI workflow, migrations, and development docs.
- **Acceptance:** install and run the documented checks from a clean checkout.
- **Tests required:** package import and CI checks.

## M1 — Identity, tenancy, and database security (implemented; deployment verification pending)

- **Objective:** enforce organization and workspace boundaries in PostgreSQL and through scoped application credentials.
- **Tasks:** separate migrator/runtime/bootstrap/test/worker roles; RLS on current tenant-owned tables; composite tenant constraints; HMAC API keys with scopes/expiry/revoke/rotate; transaction-local context; request IDs, readiness, and rate limits.
- **Dependencies:** M0.
- **Deliverables:** identity/workspace/API-key REST endpoints, role provisioning, security migrations, and PostgreSQL integration tests.
- **Acceptance:** runtime cannot own or bypass RLS; active key context is required; cross-tenant references fail; pooled transactions do not retain tenant context.
- **Tests required:** role privileges, cross-tenant read/write/delete, key lifecycle, bootstrap, FK enforcement, rollback and pool reuse, Redis rate limiting.
- **Current evidence:** the complete suite passed against isolated PostgreSQL 18.1 with repository roles and migrations: 25 passed, 1 Redis-dependent test skipped. The pinned Compose PostgreSQL 16/pgvector plus Redis CI run remains outstanding.

## M2 — Document ingestion and keyword retrieval (implemented; production storage remains open)

- **Objective:** upload, process, version, and search documents within existing organization/workspace boundaries.
- **Tasks:** validation, tenant-aware local storage, extraction, normalization, chunking, durable PostgreSQL jobs, retries/leases, version publication, status, reindex, deletion, and keyword search.
- **Dependencies:** M1.
- **Deliverables:** knowledge-base APIs; PDF, DOCX, TXT, Markdown, CSV, and XLSX support; separate worker; current-version keyword retrieval with provenance.
- **Acceptance:** uploads return a durable queued record; interrupted jobs can be reclaimed; failed replacement preserves the prior searchable version; deletion removes rows from search.
- **Tests required:** file validation/extraction, tenant paths, role restrictions, job retry and lease recovery, version history, deletion, search isolation.
- **Current evidence:** integration tests exercise these paths on PostgreSQL 18.1. The local filesystem adapter is not an S3-compatible or encrypted object-storage service.

## M3 — Trusted host authorization context (planned)

- **Objective:** let a host application's existing identity and permissions constrain OmniMind retrieval.
- **Tasks:** threat model and server-to-server context contract; issuer/audience/signature/freshness verification; subject/group/resource policy evaluation; fail-closed behavior; retrieval filtering before results are returned.
- **Dependencies:** M1 and M2.
- **Deliverables:** one documented integration and a tested, policy-enforced retrieval slice. Do not accept raw client-supplied user IDs or unsigned claims.
- **Acceptance:** restricted evidence is not returned to an unauthorized principal; invalid/missing context fails closed; revocation behavior has an explicit consistency point; tenant isolation remains unchanged.
- **Tests required:** cross-user/group/resource denial, forged and expired context, permission revocation, cross-tenant access, and authorization-before-result checks against PostgreSQL.

## M4 — Retrieval quality and grounded answers (planned)

- **Objective:** add retrieval options and evidence-grounded answer generation after the authorization boundary exists.
- **Tasks:** retrieval evaluation, embedding profile/index compatibility, semantic and hybrid retrieval, filtering/reranking interfaces, provider gateway, citation validation, and abstention.
- **Dependencies:** M2 and M3.
- **Deliverables:** evidence retrieval with measured quality and a model-backed answer API.
- **Current boundary:** PostgreSQL full-text keyword search exists in M2. Embeddings, vector search, hybrid ranking, generated answers, and answer citations do not exist.
- **Acceptance:** authorization precedes model context construction; every generated citation maps to evidence actually returned by authorized retrieval; insufficient evidence abstains.
- **Tests required:** retrieval evaluation, model/provider contract tests, malicious-document instruction tests, permission filtering, citation validation, abstention.

## M5 — Assistants and conversations (planned)

- **Objective:** expose reusable configured assistants through stable APIs.
- **Tasks:** assistant versions and publication, explicit knowledge bindings, response settings, conversation/message persistence, and streaming only after the non-streaming contract is stable.
- **Dependencies:** M3 and M4.
- **Deliverables:** assistant management and grounded chat APIs.
- **Acceptance:** an assistant can access only bound, authorized knowledge; version publication is immutable; citations refer to authorized retrieved evidence.
- **Tests required:** API contract, binding denial, tenant/user authorization, conversation consistency, streaming and failure behavior.

## M6 — SDKs and release (planned)

- **Objective:** provide predictable typed clients after public API contracts settle.
- **Tasks:** Python and TypeScript SDKs, timeouts, errors, pagination, streaming, examples, release automation, and migration guidance.
- **Dependencies:** stable APIs from M3–M5.
- **Deliverables:** `omnimind`, `@omnimind/sdk`, contract tests, and release artifacts.
- **Acceptance:** SDK behavior matches the API contract and examples run against a local deployment.
- **Tests required:** SDK unit/integration tests, API contract checks, full tenant security suite, deployment smoke test.

Focused issue-ready contribution drafts are in the [community issue backlog](../community/ISSUE_BACKLOG.md). The next product milestone is trusted authorization context, followed by retrieval evaluation and production storage work.

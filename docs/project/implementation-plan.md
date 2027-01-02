# Implementation plan

Each milestone is an outcome, not a date. Keep work in the modular monolith while packages share migrations, tenancy policy, and API contracts.

## M0 — Repository foundation (complete)

- **Objective:** make a reproducible Python API repository.
- **Tasks:** package metadata, settings, CI, license, contribution guidance, and local service configuration.
- **Dependencies:** none.
- **Deliverables:** installable package, CI workflow, migrations, and development docs.
- **Acceptance:** install and run the documented checks from a clean checkout.
- **Tests required:** package import and CI checks.

## M1 — Application identity, user identity, and database security (implemented; deployment verification pending)

- **Objective:** enforce organization and workspace boundaries in PostgreSQL and through scoped application credentials.
- **Tasks:** separate migrator/runtime/bootstrap/test/worker roles; RLS on current tenant-owned tables; composite tenant constraints; HMAC API keys with scopes/expiry/revoke/rotate and stable application lineage; transaction-local context; optional issuer/JWKS-verified user identity bound to app/client; explicit operator linking and activation controls; request IDs, readiness, and rate limits.
- **Dependencies:** M0.
- **Deliverables:** organization/workspace/API-key REST endpoints, optional user-token context, a trusted user identity admin command, role provisioning, security migrations, and PostgreSQL integration tests.
- **Acceptance:** runtime cannot own or bypass RLS; active key context is required; cross-tenant references fail; pooled transactions do not retain tenant context.
- **Tests required:** role privileges, cross-tenant read/write/delete, key lifecycle and rotation binding, bootstrap, JWT claim and JWKS failures, identity mapping and disablement, FK enforcement, rollback and pool reuse, Redis rate limiting.
- **Current evidence:** the complete suite passed against isolated PostgreSQL 18.1 with repository roles and migrations: 53 passed, 1 Redis-dependent test skipped. The pinned Compose PostgreSQL 16/pgvector plus Redis CI run remains outstanding.

## M2 — Document ingestion and keyword retrieval (implemented; production storage remains open)

- **Objective:** upload, process, version, and search documents within existing organization/workspace boundaries.
- **Tasks:** validation, tenant-aware local storage, extraction, normalization, chunking, durable PostgreSQL jobs, retries/leases, version publication, status, reindex, deletion, and keyword search.
- **Dependencies:** M1.
- **Deliverables:** knowledge-base APIs; PDF, DOCX, TXT, Markdown, CSV, and XLSX support; separate worker; current-version keyword retrieval with provenance.
- **Acceptance:** uploads return a durable queued record; interrupted jobs can be reclaimed; failed replacement preserves the prior searchable version; deletion removes rows from search.
- **Tests required:** file validation/extraction, tenant paths, role restrictions, job retry and lease recovery, version history, deletion, search isolation.
- **Current evidence:** integration tests exercise these paths on PostgreSQL 18.1. The local filesystem adapter is not an S3-compatible or encrypted object-storage service.

## M3 — Groups and permission-aware document retrieval (planned)

- **Objective:** let verified users receive only document content granted to them or their groups.
- **Tasks:** protected group/grant management; shared/restricted knowledge-base modes; user and group grant schema; forced-RLS checks on documents, versions, and chunks; pre-ranking search filtering; duplicate-upload non-disclosure; explicit revocation behavior.
- **Dependencies:** M1 and M2.
- **Deliverables:** restricted knowledge bases that are never enabled without RLS and API enforcement, with real-PostgreSQL leak tests and access-decision records in each change.
- **Acceptance:** restricted evidence is unavailable without a verified user and grant; manager credentials cannot read restricted content or turn a restricted base into shared; revocation affects the next request; tenant isolation remains unchanged.
- **Tests required:** cross-user/group/resource denial, forged/expired tokens, permission revocation, old versions, deleted documents, other workspaces/organizations, duplicate uploads, and authorization-before-ranking checks against PostgreSQL.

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

Focused issue-ready contribution drafts are in the [community issue backlog](../community/ISSUE_BACKLOG.md). The next product milestone is groups and permission-aware document retrieval; identity authentication alone does not restrict content.

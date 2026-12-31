# Issue-ready contribution drafts

These drafts are scoped for copying into GitHub Issues. They are proposals, not issues already opened on GitHub. Maintainers should apply `good first issue` or `help wanted` labels and link a draft to an active milestone before accepting implementation work.

## Good first issue: Add a quickstart smoke command

**Suggested labels:** `good first issue`, `documentation`, `tests`

### Problem

The quickstart is a sequence of shell commands. A new contributor has no single command that checks the documented organization → scoped key → knowledge base → upload → worker → search path against a local deployment.

### Scope

- Add a small Bash smoke script that uses the documented API and sample refund policy.
- Fail with the request path and response status when any step fails.
- Poll document status with a finite timeout and stop immediately on `failed`.
- Read bootstrap/API credentials from environment variables; never print secrets.
- Link the script from the quickstart. Keep the documented manual requests as the API reference.

### Acceptance criteria

- Against a fresh local Compose stack, the script creates an organization, issues a scoped key, uploads the sample, waits for completion, and finds the expected `30 calendar days` text.
- Script output includes resource IDs and final document status, but no key material.
- Missing configuration and API/worker failure return non-zero with an actionable message.
- No SDK, Python client dependency, or application feature is added.

### Tests

- Add a shell syntax check to CI if supported by existing runners, or document the exact manual invocation.
- Run against PostgreSQL/Redis/worker Compose services and record the result.

## Good first issue: Expand parser regression fixtures

**Suggested labels:** `good first issue`, `tests`, `help wanted`

### Problem

PDF and DOCX extraction have fewer regression fixtures than the text, CSV, and XLSX paths. Parser upgrades can change extraction behavior or error handling without an obvious failure.

### Scope

- Add tiny generated or license-safe fixtures for a text PDF and a DOCX containing a paragraph and table.
- Cover malformed PDF/DOCX and empty extractable content behavior.
- Assert normalized text and clear processing outcome; do not assert incidental parser whitespace.
- Keep fixtures small and do not add customer documents.

### Acceptance criteria

- Tests exercise the real `extract_text` implementation for PDF and DOCX.
- Malformed inputs fail through the supported ingestion error path without exposing content in logs/responses.
- Existing upload size and archive-expansion protections remain unchanged.

### Tests

- Run focused ingestion unit tests and the full pytest suite.
- Run Ruff and MyPy.

## Engineering issue: Add cursor pagination to collection APIs

**Suggested labels:** `help wanted`, `api`, `database`

### Problem

Organization, workspace, knowledge-base, document, and API-key list endpoints currently return unpaginated collections. Large tenants will create unpredictable response sizes and query costs.

### Scope

- Propose one consistent cursor/limit response contract and apply it to existing list endpoints.
- Use stable ordering with a unique tie-breaker and add only indexes justified by query plans.
- Preserve API-key scopes, workspace restrictions, RLS, and current response fields within the page envelope.
- Document compatibility behavior and update OpenAPI-generated schemas.

### Acceptance criteria

- Cursors cannot broaden tenant/workspace scope or be used to read another tenant's rows.
- Stable pagination has no duplicates or omissions when rows share a timestamp.
- Invalid/oversized limits and malformed cursors return structured 422 responses.
- Existing clients have a documented migration path.

### Tests

- PostgreSQL tests cover page boundaries, equal sort timestamps, workspace scope, and cross-tenant attempts.
- API contract tests cover cursor validation and response shape.
- Run formatting, lint, MyPy, and the full PostgreSQL suite.

## Engineering issue: Define a trusted host-authorization context

**Suggested labels:** `security`, `architecture`, `help wanted`

### Problem

OmniMind currently understands API-key scopes and organization/workspace RLS only. It cannot enforce an existing application's end-user, group, or document permissions during search. This must be resolved before user-specific answers are added.

### Scope

- Write a focused ADR and threat model for a server-to-server authorization context.
- Define trusted issuer, audience, tenant binding, subject/group/resource claims, expiry, signature/key rotation, replay and revocation behavior, and failure semantics.
- Explain how this context can narrow an API key's authority but can never widen it.
- Specify where policy filtering occurs relative to retrieval and any future model context construction.
- Preserve host identity providers; do not introduce OmniMind password login or trust browser-supplied claims.

### Acceptance criteria

- The contract covers a host application with its own IdP and database, including a user with access to only a subset of documents.
- Invalid, missing, expired, wrong-audience, and cross-tenant context fails closed.
- The ADR identifies key-management, cache/revocation, group-size, and permission-change consistency trade-offs.
- The proposal includes a PostgreSQL test matrix before implementation begins.

### Tests

- Documentation examples are schema-validated or accompanied by contract fixtures.
- Maintainer review approves the trust boundary before an implementation issue is opened.

## Engineering issue: Introduce a production object-storage adapter

**Suggested labels:** `help wanted`, `storage`, `architecture`

### Problem

The current filesystem adapter is suitable for local use and requires API/worker shared storage. Self-hosted deployments need a durable, tenant-aware storage option that can be backed up independently from database state.

### Scope

- Define a small storage interface matching current put/get/delete needs.
- Preserve the local adapter and add an optional S3-compatible implementation only after reviewing dependency and credential choices.
- Keep bucket/object identity tenant-prefixed and opaque; never expose credentials or full storage URLs through the API.
- Define object cleanup behavior for failed database commits, document deletion, and missing objects.
- Document required versioning, encryption, backup, and restore settings without claiming OmniMind configures them automatically.

### Acceptance criteria

- API and worker use the same configured adapter without changing public upload/search contracts.
- Storage failures are retryable where safe and do not publish an unusable document version.
- Tests cover tenant path construction, missing objects, deletion, and failed writes using a local test adapter.
- No new production dependency is added without a documented reason and license review.

### Tests

- Adapter contract tests run without external credentials.
- Optional integration tests run against a documented local S3-compatible service when available.
- Run the full PostgreSQL suite and the storage-focused tests.

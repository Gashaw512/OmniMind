# OmniMind tenancy security review

**Review scope:** API authentication, PostgreSQL ownership and privileges, RLS policy behavior, transaction context, tenant foreign keys, API-key lifecycle, and the local/CI database setup.

**Current disposition:** remediation is implemented for the findings below. PostgreSQL controls and API-key lifecycle have targeted integration coverage. The current complete suite passed against an isolated PostgreSQL 18.1 cluster using repository role bootstrap SQL and migrations: 53 passed, 1 Redis-dependent test skipped. The Docker Compose PostgreSQL 16 image and Redis service have not yet been verified together.

## Findings

### OMNI-SEC-001 — Runtime and migration privileges were shared

- **Severity:** High
- **Evidence:** the original Compose service used one `omnimind` login for application and migration activity. That login owned the database objects and could change grants, DDL, and RLS policies. `FORCE ROW LEVEL SECURITY` does not make a table owner an appropriate application principal because the owner can alter the policy.
- **Remediation:** local provisioning now creates `omnimind_migrator`, `omnimind_runtime`, `omnimind_bootstrap`, and `omnimind_test`. The migration role owns objects and is used only by the one-shot `migrate` container. Runtime has no schema `CREATE`, table ownership, superuser, `CREATEROLE`, `CREATEDB`, or `BYPASSRLS`. Bootstrap can execute one organization-provisioning function and has no direct table DML grants.
- **Verification:** PostgreSQL tests connect as `omnimind_runtime` and verify role flags, failed DDL, failed policy changes, and failure when attempting `row_security = off`. Bootstrap tests verify direct table reads and inserts are denied.

### OMNI-SEC-002 — Organization insertion had a permissive policy

- **Severity:** High
- **Evidence:** the initial migration created `tenant_organization_insert ... WITH CHECK (true)` for all roles that could reach the table.
- **Remediation:** migration 0002 removes that policy. Runtime receives no organization `INSERT` privilege. Organization, owner user, membership, initial key, and audit record are created atomically by `omnimind_bootstrap_organization`, a migration-owned `SECURITY DEFINER` function executable only by the bootstrap role. Its database role cannot read or mutate existing organization rows directly.
- **Verification:** real PostgreSQL tests reject direct bootstrap-table reads and inserts, accept the API's bootstrap flow, and authenticate the returned one-time key.

### OMNI-SEC-003 — Client-controlled tenant GUC could satisfy RLS

- **Severity:** High
- **Evidence:** the original policy trusted `current_setting('omnimind.organization_id')`. A runtime SQL client can set a custom GUC itself, so the old policy did not prove that authentication established the organization.
- **Remediation:** the API now binds `omnimind.api_key_id` and its HMAC digest with transaction-local `set_config(..., true)`. RLS calls `omnimind_current_tenant()`, a migration-owned `SECURITY DEFINER` function that resolves the organization only when the ID and digest match an unrevoked, unexpired key. A forged organization-ID setting has no effect. Missing or invalid key context yields `NULL`, which fails policy predicates.
- **Verification:** PostgreSQL tests cover missing context, a forged organization GUC, cross-tenant reads and writes, context rebind attempts, savepoint rollback, transaction rollback, and reuse of the same pooled backend connection.

### OMNI-SEC-004 — Tenant-owned rows and relationships were incomplete

- **Severity:** High
- **Evidence:** users were global, API keys had no RLS, membership referenced a user by `user_id` only, and workspace-scoped resource relationships had no composite tenant key.
- **Remediation:** users now have `organization_id` and RLS. Membership references `(organization_id, user_id)` to the matching tenant user. API keys reference `(organization_id, workspace_id)` to a workspace in the same tenant. Audit actor and optional workspace references include organization ownership. Organizations, users, memberships, workspaces, API keys, and audit events all have forced RLS policies using the authenticated-key-derived tenant; workspace-bound keys are additionally constrained by RLS to their workspace.
- **Remediation:** audit events are append-only for runtime and test principals; they receive only `SELECT` and `INSERT` grants.
- **Verification:** tests confirm tenant A cannot read tenant B users, memberships, organizations, or workspaces. Cross-tenant membership and API-key/workspace references fail their composite foreign keys.

### OMNI-SEC-005 — API-key lookup and lifecycle were insufficient

- **Severity:** High
- **Evidence:** the initial API performed a global API-key table lookup using an unkeyed SHA-256 digest. Keys had no enforced expiry or scopes, and no rotation endpoint or last-used tracking existed.
- **Remediation:** keys now use 256-bit random secrets, a public UUID identifier and visible prefix, and HMAC-SHA-256 using `OMNIMIND_API_KEY_PEPPER`. Only the HMAC digest is stored. A restricted database function resolves one active key without granting runtime a global API-key scan. Keys carry organization ownership, optional workspace scope, explicit API scopes, expiry, revocation, and last-used timestamp. Create, list, revoke, and rotate endpoints are implemented; create and rotate show the secret once. Key lifecycle writes create tenant-scoped audit events. The former unkeyed-SHA keys are revoked by migration 0002.
- **Verification:** PostgreSQL API tests reject expired and revoked keys, prove old keys stop working after rotation, prove the replacement works, verify scope and workspace restrictions, and confirm `last_used_at` updates.

### OMNI-SEC-006 — Tenant context lived in Session state beyond transaction boundaries

- **Severity:** Medium
- **Evidence:** the original `Session.info` organization value was not explicitly cleared at request teardown. The existing dependency did close its request-scoped Session, and PostgreSQL `SET LOCAL` reset at transaction end, so a cross-request leak was not demonstrated. A reused Session would reapply its stored context on a later transaction, and the lifecycle was not covered by tests.
- **Remediation:** the API stores the verified key ID/digest only for the request Session. Every PostgreSQL transaction receives them with transaction-local `set_config`; the database revalidates key state for RLS. Request teardown rolls back any open transaction and clears Session context. A Session cannot switch to a different credential, and cannot first bind inside a savepoint.
- **Verification:** integration tests force a one-connection pool, assert backend PID reuse, verify settings are empty after request cleanup, verify rollback cleanup, and check parent context behavior after nested rollback.

### OMNI-SEC-007 — Previous tests did not exercise PostgreSQL security behavior

- **Severity:** Medium
- **Evidence:** the previous API test used SQLite, which does not implement PostgreSQL RLS, role ownership, transaction-local custom settings, or PostgreSQL composite-constraint behavior.
- **Remediation:** SQLite tenancy assertions were removed. `tests/integration/test_postgres_security.py` exercises the actual runtime role against PostgreSQL. Compose provisions separate roles and an isolated `omnimind_test` database; CI starts PostgreSQL and Redis, applies Alembic as the migration role, then runs the PostgreSQL suite as runtime/bootstrap/test principals.
- **Verification:** the complete suite passed locally on PostgreSQL 18.1 with runtime, bootstrap, test, worker, and migration roles. The Redis test skips when Redis is unavailable. The Docker image run still needs CI or a Docker-enabled environment.

### OMNI-SEC-008 — Errors, correlation, readiness, and admission controls were missing

- **Severity:** Medium
- **Evidence:** prior errors used inconsistent FastAPI responses, there was no request ID, readiness did not verify the database, and no rate limiter was configured.
- **Remediation:** the API now emits a consistent error envelope and validated `X-Request-ID`, logs request metadata without headers or exception parameter values, checks PostgreSQL and Redis on `/ready`, and uses an atomic Redis fixed-window counter. Development can fall back to process-local limiting; non-development returns 503 if Redis is unavailable.
- **Verification:** PostgreSQL API tests check correlation IDs and error shape. The Redis round-trip/limit test runs when the configured Redis service is reachable and is included in CI's Compose test stack.

## Control state

| Control | Implementation | Verification |
| --- | --- | --- |
| Runtime/migration/bootstrap/test roles separated | Implemented | Local PostgreSQL role tests passed; Docker image run pending |
| Runtime cannot own tables or bypass RLS | Implemented | Tested as `omnimind_runtime` on PostgreSQL 18 |
| Tenant RLS on every current tenant-owned table | Implemented | Cross-tenant tests passed |
| Workspace-scoped API keys enforced in RLS | Implemented | Direct PostgreSQL key-scope test passed |
| Tenant context is transaction-local and credential-derived | Implemented | Pool, rollback, nested transaction tests passed |
| Composite tenant foreign keys | Implemented | Cross-tenant relationship tests passed |
| API-key HMAC, expiry, revoke, rotation, scopes, audit | Implemented | Lifecycle API tests passed |
| PostgreSQL-backed job creation and worker publishing grants | Implemented | Upload and worker tests passed with restricted role grants |
| Redis-backed rate limiting | Implemented | Docker/Redis integration test configured; one local test skipped because Redis was unavailable |
| PostgreSQL 16 pgvector Compose image | Configured | Not executed here; Docker is unavailable |

## Residual risks and operational requirements

- The API process holds runtime and bootstrap DB credentials. Bootstrap is table-locked and can only call the organization-creation function, but a full API-process compromise can still provision organizations. Keep bootstrap credentials separate in a secret manager and rotate them.
- The HMAC pepper must be at least 32 random bytes and stored outside PostgreSQL. Rotating it invalidates all existing API keys because raw secrets are never stored; plan coordinated key replacement.
- Do not enable SQL parameter logging for API authentication statements. The HMAC digest is not the original secret, but is a credential-equivalent proof for the database authentication function.
- The local PostgreSQL test used PostgreSQL 18, while Compose pins PostgreSQL 16. CI is configured to run the same migrations and tests with the Compose pgvector/PostgreSQL 16 image; that run has not been observed in this environment.
- Rate limiting is per client IP. Deployments behind proxies must configure trusted proxy handling at the edge and should keep the API from accepting spoofed forwarding headers as identity.
- RLS currently enforces organization and optional workspace scope. User sessions, group claims, document ACLs, and authorization context from a host identity provider are not implemented; do not treat the current API key as an end-user permission decision.
- SSO, user-session authentication, fine-grained membership administration, and audit retention/immutability remain future work.


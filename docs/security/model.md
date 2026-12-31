# Security architecture

## Database principals

| Role | Purpose | Privileges |
| --- | --- | --- |
| `omnimind_migrator` | One-shot Alembic migrations | Owns schema objects and functions; credentials are mounted only in the migration container |
| `omnimind_runtime` | Normal API queries | No superuser, `BYPASSRLS`, database/role creation, schema creation, or table ownership; tenant-scoped DML only |
| `omnimind_worker` | Durable ingestion jobs | No superuser, `BYPASSRLS`, schema ownership, or direct global tenant access; job claim uses a restricted function and document access is tenant-scoped |
| `omnimind_bootstrap` | Organization onboarding | Can execute only `omnimind_bootstrap_organization`; no direct table DML |
| `omnimind_test` | Isolated automated test principal | Non-owner and no `BYPASSRLS`; same tenant policies apply |

`infrastructure/docker/init-roles.sql` provisions development roles on a fresh volume. Production operators must provision equivalent logins and grants through their database administration process. Do not pass migration credentials to the API container.

## Tenant context and RLS

Every current tenant-owned table has forced RLS: organizations, users, memberships, workspaces, API keys, audit events, knowledge bases, documents, document versions, document chunks, and ingestion jobs. Runtime tenant identity is derived by `omnimind_current_tenant()` from an active API-key ID and HMAC digest. The API sets both values with transaction-local `set_config(..., true)` after the restricted authentication function validates the key. The worker claim function returns one job and its organization; the worker sets a transaction-local organization context while processing that job. Runtime and worker contexts are accepted only for their respective database roles. Request teardown rolls back and clears session state; PostgreSQL local settings reset at transaction completion. A forged `omnimind.organization_id` value has no policy effect. Workspace-scoped keys are additionally restricted by `omnimind_current_workspace()` policies, while document policies inherit workspace scope through knowledge bases. The worker has column-level updates for lifecycle fields; version content identity fields are protected by grants and a database trigger.

For job creation, the runtime role can insert an ingestion job and select only its server-generated `available_at`, `created_at`, and `updated_at` columns, which SQLAlchemy reads through `INSERT ... RETURNING`. It cannot read job state or other job fields. The worker can update lifecycle fields and the document's `current_version_id` when publishing a successfully processed revision.

The migration role owns security-definer functions and has explicit all-row policies because `FORCE ROW LEVEL SECURITY` also subjects table owners to RLS. Runtime cannot alter those functions or policies. The organization bootstrap role has only `EXECUTE` on the provisioning function; it cannot read organizations or insert rows directly. The function atomically creates an organization, tenant-owned owner identity, membership, initial API key, and audit event.

Tenant-owned foreign keys include organization ID: membership-to-user, API-key-to-workspace, and audit-actor-to-key. This prevents cross-tenant references even when application filters are absent.
Audit rows are append-only for runtime and test principals; those roles receive only `SELECT` and `INSERT` table grants.

## What the current policies authorize

The API checks API-key scopes before each route operation. RLS then limits database rows by organization and optional workspace. Search applies both controls before returning evidence. Documents currently have no end-user, group, or document-level ACL model; a valid key with `search:read` can search all indexed documents visible in its organization/workspace scope. The API does not accept host-application user claims or permission lists. Integrators must not treat their own user login as enforced by OmniMind until a trusted authorization-context interface exists.

The planned integration contract must let an existing identity system remain authoritative. It should accept only authenticated server-to-server context, map verified user/group/resource entitlements to policy, and filter evidence before retrieval results reach a caller or any future LLM. No LLM or client-provided identifier may decide access.

## API keys

Keys use a UUID identifier and `omni_v1_` prefix plus a 256-bit random secret. The API computes HMAC-SHA-256 using the separately stored `OMNIMIND_API_KEY_PEPPER`. PostgreSQL stores only the keyed digest, prefix, scopes, workspace restriction, expiry, revocation timestamp, and last-used timestamp. The initial secret and create/rotate secrets are returned once; no route returns a stored digest.

Authentication calls a narrow migration-owned function by key ID and digest. It rejects revoked and expired keys and updates `last_used_at`. The API key's scopes cannot exceed the caller's scopes; workspace-scoped keys are restricted to that workspace. Key create, revoke, and rotation operations create audit events. Rotation revokes the previous key in the same transaction that inserts the replacement.

Changing the HMAC pepper invalidates all existing keys because plaintext secrets are intentionally unrecoverable. Plan credential replacement before changing it. Keep SQL parameter logging disabled for authentication statements because the HMAC digest is a database credential proof.

## Request and service controls

Request IDs are accepted only when they match a bounded safe character set; otherwise the API generates a UUID. Error responses are consistent and avoid exposing validation or database details. Request logs include method, path, status, and correlation ID but do not include authorization headers or request bodies.

Redis supplies an atomic fixed-window rate limiter by client IP. Development has a process-local fallback when Redis is unavailable. Other environments fail request admission with 503, and `/ready` checks both PostgreSQL and Redis.

## Verification state

The latest recorded complete local suite passed against an isolated PostgreSQL 18.1 cluster initialized with the repository role bootstrap SQL and migrations: **25 passed, 1 skipped**. The skipped test needs Redis. The Compose PostgreSQL 16 image and Redis-backed test have not yet been verified together. See the [current project status](../project/status.md) for the verification boundary and the [tenancy security review](tenancy-review.md) for the finding-by-finding record.


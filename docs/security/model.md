# Security architecture

## Database principals

| Role | Purpose | Privileges |
| --- | --- | --- |
| `omnimind_migrator` | One-shot Alembic migrations and trusted identity administration | Owns schema objects and functions; credentials are provided only to migration/admin commands, never the API or worker |
| `omnimind_runtime` | Normal API queries | No superuser, `BYPASSRLS`, database/role creation, schema creation, or table ownership; tenant-scoped DML only |
| `omnimind_worker` | Durable ingestion jobs | No superuser, `BYPASSRLS`, schema ownership, or direct global tenant access; job claim uses a restricted function and document access is tenant-scoped |
| `omnimind_bootstrap` | Organization onboarding | Can execute only `omnimind_bootstrap_organization`; no direct table DML |
| `omnimind_test` | Isolated automated test principal | Non-owner and no `BYPASSRLS`; same tenant policies apply |

`infrastructure/docker/init-roles.sql` provisions development roles on a fresh volume. Production operators must provision equivalent logins and grants through their database administration process. Do not pass migration credentials to the API container.

## Tenant context and RLS

Every current tenant-owned table has forced RLS: organizations, users, memberships, workspaces, API keys, external user identity links, audit events, knowledge bases, documents, document versions, document chunks, and ingestion jobs. Runtime tenant identity is derived by `omnimind_current_tenant()` from an active API-key ID and HMAC digest. The API sets both values with transaction-local `set_config(..., true)` after the restricted authentication function validates the key. The worker claim function returns one job and its organization; the worker sets a transaction-local organization context while processing that job. Runtime and worker contexts are accepted only for their respective database roles. Request teardown rolls back and clears session state; PostgreSQL local settings reset at transaction completion. A forged `omnimind.organization_id` value has no policy effect. Workspace-scoped keys are additionally restricted by `omnimind_current_workspace()` policies, while document policies inherit workspace scope through knowledge bases. The worker has column-level updates for lifecycle fields; version content identity fields are protected by grants and a database trigger.

For job creation, the runtime role can insert an ingestion job and select only its server-generated `available_at`, `created_at`, and `updated_at` columns, which SQLAlchemy reads through `INSERT ... RETURNING`. It cannot read job state or other job fields. The worker can update lifecycle fields and the document's `current_version_id` when publishing a successfully processed revision.

The migration role owns security-definer functions and has explicit all-row policies because `FORCE ROW LEVEL SECURITY` also subjects table owners to RLS. Runtime cannot alter those functions or policies. The organization bootstrap role has only `EXECUTE` on the provisioning function; it cannot read organizations or insert rows directly. The function atomically creates an organization, tenant-owned owner identity, membership, initial API key, and audit event.

Tenant-owned foreign keys include organization ID: membership-to-user, external-identity-to-user, API-key-to-workspace, and audit-actor-to-key/user. This prevents cross-tenant references even when application filters are absent. Runtime cannot modify user activation or application-key lineage; a trusted operator command uses the migration credential for identity linking and disabling.
Audit rows are append-only for runtime and test principals; those roles receive only `SELECT` and `INSERT` table grants.

## What the current policies authorize

The API checks API-key scopes before each route operation. RLS then limits database rows by organization and optional workspace. Search applies both controls before returning evidence. An optional OIDC-compatible user token can now be verified and mapped to an active organization user, but the user identity is not an authorization input yet. Documents have no end-user, group, or document-level ACL model; a valid key with `search:read` can still search all indexed documents visible in its organization/workspace scope. See [verified user identity](user-identity.md); do not treat its authentication result as document permission enforcement.

The planned integration contract must let an existing identity system remain authoritative. It should accept only authenticated server-to-server context, map verified user/group/resource entitlements to policy, and filter evidence before retrieval results reach a caller or any future LLM. No LLM or client-provided identifier may decide access.

## API keys and optional user identity

Keys use a UUID identifier and `omni_v1_` prefix plus a 256-bit random secret. The API computes HMAC-SHA-256 using the separately stored `OMNIMIND_API_KEY_PEPPER`. PostgreSQL stores only the keyed digest, prefix, scopes, workspace restriction, expiry, revocation timestamp, and last-used timestamp. The initial secret and create/rotate secrets are returned once; no route returns a stored digest.

Authentication calls a narrow migration-owned function by key ID and digest. It rejects revoked and expired keys and updates `last_used_at`. The API key's scopes cannot exceed the caller's scopes; workspace-scoped keys are restricted to that workspace. Key create, revoke, and rotation operations create audit events. Rotation revokes the previous key in the same transaction that inserts the replacement.

API keys carry a stable application ID across rotations. When supplied, an end-user token must pass signature, issuer, audience, expiry, not-before, and authorized-client checks and match server configuration for that API key's organization/application. The subject must be explicitly linked to an active organization user and membership. Missing tokens preserve existing behavior; invalid supplied tokens fail closed. Identity checks are audited without tokens or subject values. User identity does not currently narrow document access.

Changing the HMAC pepper invalidates all existing keys because plaintext secrets are intentionally unrecoverable. Plan credential replacement before changing it. Keep SQL parameter logging disabled for authentication statements because the HMAC digest is a database credential proof.

## Request and service controls

Request IDs are accepted only when they match a bounded safe character set; otherwise the API generates a UUID. Error responses are consistent and avoid exposing validation or database details. Request logs include method, path, status, and correlation ID but do not include authorization headers or request bodies.

Redis supplies an atomic fixed-window rate limiter by client IP and a separate bucket keyed by a server-HMAC of the complete API credential for identity checks. Development has a process-local fallback when Redis is unavailable. Other environments fail request admission with 503, and `/ready` checks both PostgreSQL and Redis.

## Verification state

The last fully configured local suite passed against an isolated PostgreSQL 18.1 cluster initialized with repository role bootstrap SQL and migrations: **53 passed, 1 skipped**. The skipped test needs Redis. The current documentation/demo review environment lacks Docker and configured PostgreSQL test URLs, so its suite did not rerun those integration cases. See the [current project status](../project/status.md) for the verification boundary and the [tenancy security review](tenancy-review.md) for the finding-by-finding record.


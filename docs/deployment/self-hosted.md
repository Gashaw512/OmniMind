# Self-hosted deployment

OmniMind is one Python application with separately runnable API and worker processes. PostgreSQL stores tenant records, versions, jobs, and chunks; Redis provides API rate limiting. Document originals currently use a local filesystem adapter shared by the API and worker. No separate SaaS implementation or production deployment profile exists.

The [Compose stack](docker.md) is for local development and integration testing. It is configured for PostgreSQL 16 and Redis; that complete deployment has not yet been verified. The latest recorded PostgreSQL integration run used PostgreSQL 18.1 and skipped the Redis-dependent rate-limit test.

## Deployment responsibilities

1. Provision separate migration, runtime, bootstrap, and worker database roles. Runtime and worker roles must not own tenant tables or have `BYPASSRLS`.
2. Keep role passwords, `OMNIMIND_BOOTSTRAP_API_KEY`, and `OMNIMIND_API_KEY_PEPPER` in a secret manager. The pepper needs at least 32 random bytes; changing it invalidates existing API keys.
3. Run `alembic upgrade head` with the migration principal in a controlled deployment step. Do not provide its DSN to the API or worker.
4. Give the API and worker distinct database credentials. Configure the same durable `OMNIMIND_STORAGE_PATH` for both processes.
5. Configure Redis, TLS, ingress limits, trusted proxy handling, logs, backups, and restore monitoring before exposing the API.
6. Back up both PostgreSQL and uploaded files. A database-only backup cannot restore original documents.

The complete role and policy design is in the [security model](../security/model.md). Local environment variables and test database URLs are covered by [development setup](../development/setup.md).

## Current access limits

OmniMind enforces API-key scopes and organization/optional workspace boundaries. It can also verify an optional server-configured end-user token and bind it to an existing active organization user. This identity is not yet used to enforce group or document ACLs. A host application must continue enforcing user permissions itself. Do not expose organization-wide keys to clients or treat verified identity as proof of document access.

## Before production use

The current repository has no production SLO or high-availability profile. Before treating a deployment as production-ready, verify its PostgreSQL and Redis versions, run the security suite with deployed roles, test PostgreSQL and file restore, and establish monitoring for the API, storage, and worker backlog. Define connection and worker limits, retention, reconciliation for orphaned files, and a credential rotation process. Implement and test host-user/resource authorization before retrieving documents with different user permissions.

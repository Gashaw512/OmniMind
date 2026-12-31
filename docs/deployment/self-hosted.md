# Self-hosted deployment

OmniMind currently ships one application codebase with separately runnable API and worker processes. Docker Compose is a local development and integration-test stack, not a production-ready deployment profile. No separate SaaS implementation exists.

## Services and state

- **PostgreSQL:** system of record for organizations, API keys, knowledge bases, document versions, jobs, chunks, and keyword search. Compose currently uses PostgreSQL 16 with the pgvector image, although current code does not yet use pgvector.
- **Redis:** request rate limiter. `/ready` returns 503 when the configured Redis backend is unavailable outside development.
- **API:** FastAPI on `/v1`, connected as `omnimind_runtime` plus the narrowly privileged bootstrap role.
- **Worker:** `python -m apps.worker.main`, connected as `omnimind_worker`. It claims durable jobs from PostgreSQL and must mount the same original-file path as the API.
- **Original files:** the current adapter is local filesystem storage. Use a durable shared filesystem and backup policy for a multi-process self-hosted deployment. S3-compatible storage and object encryption are not implemented.

## Deployment sequence

1. Have a DBA provision separate migration, runtime, bootstrap, and worker roles using the grants in the migrations. Runtime and worker must not own tables or have `BYPASSRLS`.
2. Store database credentials, `OMNIMIND_BOOTSTRAP_API_KEY`, and `OMNIMIND_API_KEY_PEPPER` in a secret manager. The pepper must contain at least 32 random bytes; rotating it invalidates existing API keys.
3. Run `alembic upgrade head` as the migration role in a controlled release step. Do not give the migration URL to API or worker processes.
4. Start the API and worker with their distinct database URLs. Configure the same `OMNIMIND_STORAGE_PATH` for both processes and make it durable and writable only by those services.
5. Configure Redis, TLS, ingress/request limits, trusted proxy behavior, logs, backups, and restore monitoring before exposing the API.
6. Create an organization through the protected bootstrap endpoint and issue a restricted key for the integration.

The `.env.example` documents all current settings. Do not copy its placeholder credentials into a public or production deployment. The [Docker guide](docker.md) covers local role provisioning and PostgreSQL test setup.

## Identity and access limits

The current service enforces API-key scopes and organization/optional workspace boundaries. It does not authenticate end users or enforce groups and per-document ACLs. A host application can retain its own identity provider, but cannot yet pass a trusted user entitlement context for OmniMind to apply during search. Do not expose an organization-wide key in a client or use it to claim user-specific authorization.

## Before a production claim

Verify the exact PostgreSQL major version and Redis topology; run the full security suite against those roles; establish tested backup/restore and file reconciliation; set connection and worker limits; and implement monitoring/alerting and credential rotation procedures. No production SLO or high-availability deployment profile is provided yet.

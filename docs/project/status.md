# Project status

OmniMind is an early, pre-release API and document-retrieval foundation. This page is the current summary of implementation maturity; the [roadmap](roadmap.md) records intended sequence.

| State | Capability | Evidence and boundary |
| --- | --- | --- |
| Implemented; locally integration-tested | Organizations, workspaces, scoped API keys, and tenant isolation | PostgreSQL 18.1 tests cover API-key scopes and organization/optional workspace RLS. |
| Implemented; locally tested | Optional end-user identity verification | JWT signature/JWKS, issuer, audience, expiry, not-before, client/application binding, explicit identity links, active users, and audit reason codes. Identity does not restrict document access. |
| Configured; Docker verification pending | Keycloak identity demo | A separate loopback-only Compose overlay and CI job exercise valid, forged, expired, disabled, and absent-token scenarios with fake data. Docker is unavailable in the current review environment. |
| Implemented; locally integration-tested | Knowledge bases, document versions, durable jobs, and worker | PostgreSQL-backed jobs and a separate worker with leases, retries, and recovery. File originals use the local filesystem adapter. |
| Implemented; locally integration-tested | Keyword retrieval | PostgreSQL full-text search over the successfully published document version, with chunk and document metadata. |
| Configured; deployment verification pending | PostgreSQL 16/Redis Compose stack | Compose and CI configuration exist. The recorded local suite used PostgreSQL 18.1; one Redis-dependent test skipped. The pinned Compose deployment and remote GitHub Actions run have not been verified here. |
| Planned | Groups, document grants, and permission-aware retrieval | User/group permissions are not enforced by document APIs or search. |
| Planned | Connectors, embeddings, semantic/hybrid search, assistants, models, and SDKs | These are not implemented in the current repository. |
| Proposed | Agent execution and orchestration | Consider after permission-aware retrieval and model-backed answers are implemented and evaluated. |

## Verification record

The last fully configured PostgreSQL 18.1 suite used repository roles and migrations: **53 passed, 1 Redis-dependent test skipped**. In the current review environment, `pytest -q` reported **27 passed, 27 skipped** because PostgreSQL/Redis test URLs were not configured; Docker is unavailable, so the end-to-end identity demo has not run locally. Format, lint, and type checks passed, and the strict MkDocs build passed. The Compose PostgreSQL 16/Redis stack and remote Actions results still require CI verification.

The project has no production deployment profile or SLO. User/group/document authorization, S3-compatible storage, metrics/traces, pagination, and restore verification remain gaps. RLS protects tenant and optional workspace boundaries; it does not yet enforce per-user permissions.


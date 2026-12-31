# Project status

OmniMind is an early, pre-release API and document-retrieval foundation. This page is the current summary of implementation maturity; the [roadmap](roadmap.md) records intended sequence.

| State | Capability | Evidence and boundary |
| --- | --- | --- |
| Implemented; locally integration-tested | Organizations, workspaces, scoped API keys, and tenant isolation | PostgreSQL 18.1 test run; API-key scopes and organization/optional workspace RLS. No end-user or document ACL enforcement. |
| Implemented; locally integration-tested | Knowledge bases, document versions, durable jobs, and worker | PostgreSQL-backed jobs and a separate worker with leases, retries, and recovery. File originals use the local filesystem adapter. |
| Implemented; locally integration-tested | Keyword retrieval | PostgreSQL full-text search over the successfully published document version, with chunk and document metadata. |
| Configured; deployment verification pending | PostgreSQL 16/Redis Compose stack | Compose and CI configuration exist. The recorded local suite used PostgreSQL 18.1; one Redis-dependent test skipped. The pinned Compose deployment and remote GitHub Actions run have not been verified here. |
| Planned | User/group/resource authorization, connectors, embeddings, semantic/hybrid search, assistants, models, and SDKs | These are not implemented in the current repository. |
| Proposed | Agent execution and orchestration | Consider after permission-aware retrieval and model-backed answers are implemented and evaluated. |

## Verification record

The latest recorded full local suite used an isolated PostgreSQL 18.1 instance initialized with repository roles and migrations: **25 passed, 1 Redis-dependent test skipped**. Ruff format, Ruff lint, MyPy, `pip check`, and `git diff --check` were also recorded as passing in that session. This does not establish that the PostgreSQL 16 Compose stack or remote Actions workflows pass.

The project has no production deployment profile or SLO. User identity/resource authorization, S3-compatible storage, metrics/traces, pagination, and restore verification remain gaps. RLS currently protects tenant and optional workspace boundaries; it does not confer per-user permissions.


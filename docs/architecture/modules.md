# Module boundaries

OmniMind is a modular monolith. The API and worker are separate processes, but share one codebase, migrations, and PostgreSQL database.

| Path | Responsibility |
| --- | --- |
| `apps/api` | FastAPI routes, authentication dependencies, and public request/response schemas |
| `apps/worker` | PostgreSQL-backed job claiming, lease recovery, retries, and document processing |
| `packages/core` | Settings, database sessions, tenant context, and request rate limiting |
| `packages/identity` | Organization, membership, API-key lineage, external user identity, workspace, knowledge-base, document, version, and job models; user-token verification |
| `packages/knowledge` | File validation, extraction, normalization, chunking, and local filesystem storage |
| `migrations` | Alembic schema, grants, constraints, and row-level security policies |

The worker is a process boundary, not an independent microservice. No assistant runtime, connector framework, model gateway, SDK, or frontend package exists yet. The current identity and database enforcement boundary is described in the [security model](../security/model.md); the overall request and ingestion flows are in the [architecture overview](overview.md).


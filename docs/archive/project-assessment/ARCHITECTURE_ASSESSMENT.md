# Architecture assessment

## Current design

OmniMind is a Python monorepo and modular monolith. FastAPI handles HTTP; `packages/core` owns configuration and SQLAlchemy transaction context; `packages/identity` owns tenant and knowledge models; `packages/knowledge` handles file validation/extraction/chunking and local storage; `apps/worker` runs durable ingestion jobs. PostgreSQL owns tenant policy, document versions, jobs, and keyword search. Redis backs request rate limiting.

The worker is independently runnable but shares the app's migrations, database, and package code. That is a practical process split for background work without introducing another service or queue dependency.

## Strengths

- The public boundary is a versioned REST API, independent of a frontend.
- Tenant context is verified against an API key and bound transaction-locally.
- Forced PostgreSQL RLS and composite foreign keys back up application checks.
- Runtime, bootstrap, migration, test, and worker roles are separate.
- Document versions and ingestion jobs are persistent; chunks refer to a specific version.
- Search returns the evidence text and source identifiers rather than claiming to generate answers.
- The core pipeline does not depend on an agent framework or a single model vendor.

## Current boundaries and gaps

1. **Authorization is key-level, not end-user-level.** API scopes and organization/workspace RLS are implemented. User sessions, groups, and document ACLs are not. The public direction should preserve existing host identity and accept only verified server-to-server context in a future policy boundary.
2. **Storage is local filesystem only.** The API and worker need the same durable path. S3-compatible storage, object encryption, reconciliation, and retention are not implemented.
3. **Retrieval is keyword-only.** There are no embeddings, vector schema, hybrid ranking, reranking, evaluation corpus, or generated citations.
4. **There is no assistant/model runtime.** Assistant bindings, provider adapters, grounded generation, and abstention must follow authorized retrieval, not precede it.
5. **Collection APIs are unpaginated.** Cursor pagination should precede large organization datasets.
6. **Operational visibility is basic.** There are health/readiness checks and structured request logs, but no metrics, traces, or SLOs.
7. **Deployment evidence is incomplete.** PostgreSQL integration tests passed locally on 18.1; the exact Compose PostgreSQL 16/pgvector and Redis configuration still needs a successful CI run.

## Repository boundaries

Keep the monorepo. Modules currently share migrations, tenancy rules, and release cadence. Add SDKs under `sdks/` only when their API contract is stable; keep runnable examples in `examples/`. Extract a connector only when it has independent maintainers, dependencies, release needs, and a stable integration contract.

## Recommended sequence

1. Verify the current Compose/CI path against PostgreSQL 16 and Redis.
2. Design and test trusted host authorization context before user-specific retrieval.
3. Add pagination and evaluation around keyword retrieval.
4. Add a durable object-storage adapter.
5. Build one source connector with explicit permission and deletion semantics.
6. Add semantic retrieval, assistants, and model adapters after the authorization-before-context boundary is proven.

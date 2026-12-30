# Roadmap

Statuses reflect code and observed verification in this repository as of the current milestone.

| Milestone | State | Objective |
| --- | --- | --- |
| M0: Repository foundation | Complete | Establish maintainable package, migration, CI, and docs foundations |
| M1: Identity, tenancy, and security | In progress: local PostgreSQL verified; Docker image verification pending | Tenant roles, RLS, key lifecycle, and integration security tests |
| M2: Knowledge and ingestion | In progress | Knowledge bases, supported-file upload, extraction, chunking, status, and document deletion |
| M3: Retrieval and intelligence | In progress: keyword retrieval only | Tenant-scoped PostgreSQL full-text search with document provenance |
| M4: Assistant and conversations | Planned | Versioned assistant settings and conversation APIs |
| M5: SDKs and release | Planned | Python and TypeScript clients, contract tests, 0.1 release |

See [implementation plan](IMPLEMENTATION_PLAN.md) for acceptance criteria and test requirements. No milestone is considered complete until its stated tests run successfully.

Current M2 limitations: processing uses in-process FastAPI background tasks without durability or automatic retries; local object storage is for development; document version history, embeddings, websites, and database connectors are not implemented. Current search is keyword-only and does not generate assistant answers.


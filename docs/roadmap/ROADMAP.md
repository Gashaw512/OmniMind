# Roadmap

Statuses reflect code and observed verification in this repository as of the current milestone.

**Complete** means acceptance criteria were verified. **In progress** means only part of the outcome exists. **Experimental** describes code not suitable for durable production workloads. **Blocked** means a concrete dependency or environment currently prevents verification or delivery. Planned work is not represented as implemented.

| Milestone | State | Objective |
| --- | --- | --- |
| M0: Repository foundation | Complete | Establish maintainable package, migration, CI, and docs foundations |
| M1: Identity, tenancy, and security | In progress; Docker verification blocked in this environment | Tenant roles, RLS, key lifecycle, and integration security tests |
| M2: Knowledge and ingestion | In progress; durable jobs and revisions implemented, Docker verification pending | Knowledge bases, supported-file upload, extraction, chunking, retryable jobs, document versions, and deletion |
| M3: Retrieval and intelligence | In progress: keyword retrieval only | Tenant-scoped PostgreSQL full-text search with document provenance |
| M4: Assistant and conversations | Planned | Versioned assistant settings and conversation APIs |
| M5: SDKs and release | Planned | Python and TypeScript clients, contract tests, 0.1 release |

See [implementation plan](IMPLEMENTATION_PLAN.md) for acceptance criteria and test requirements. No milestone is considered complete until its stated tests run successfully.

Current M2 limitations: worker and migration behavior has not been verified in Docker or GitHub Actions; local object storage is for development; embeddings, websites, and database connectors are not implemented. Current search is keyword-only and does not generate assistant answers.

The local blocker for M1 is environmental: Docker was unavailable during PostgreSQL 16/Redis verification. Organization transfer and remote GitHub settings are deferred until the founder establishes an organization and approves those changes.


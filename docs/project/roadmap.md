# Roadmap

Statuses describe the current repository, not delivery dates. OmniMind currently provides organization/workspace-scoped document ingestion and PostgreSQL keyword retrieval. User and resource permissions, semantic retrieval, and generated answers remain future work.

| Area | Status | Evidence / remaining work |
| --- | --- | --- |
| Identity and tenancy | Implemented; PostgreSQL 18 integration-tested | Scoped API keys, workspace restrictions, transaction-local tenant context, forced RLS, and composite tenant constraints. PostgreSQL 16 Compose and Redis verification remains pending. |
| Knowledge bases and documents | Implemented; PostgreSQL 18 integration-tested | PDF, DOCX, TXT, Markdown, CSV, and XLSX uploads, version history, status, reindex, delete, and source metadata. |
| Ingestion execution | Implemented; PostgreSQL 18 integration-tested | PostgreSQL jobs, a separate polling worker, leases, bounded retries, interrupted-job recovery, and version-bound chunks. Filesystem storage is local-only; no S3 adapter. |
| Keyword retrieval | Implemented; PostgreSQL 18 integration-tested | Full-text query over completed chunks from the current successful version, with document/chunk provenance. |
| User, group, and resource authorization | Planned | No authenticated user context or document ACLs are accepted by search. Design a trusted server-to-server authorization context and enforce it before results leave retrieval. |
| Semantic and hybrid retrieval | Planned | No embeddings, vector columns/index, reranker, or retrieval evaluation. |
| Assistants, model gateway, grounded answers | Planned | No assistant APIs, LLM adapters, generated citations, or abstention behavior. |
| Connectors and synchronization | Planned | No website, database, or REST connector implementation. |
| SDKs and widget | Planned | No Python/TypeScript SDK or browser widget. |

## Next outcomes

1. Verify the exact Compose PostgreSQL 16/pgvector and Redis stack in CI and resolve any environment-specific failures.
2. Define and test the host-application authorization context before adding user-specific answers or document-level access rules.
3. Add retrieval evaluation and pagination around the existing keyword API.
4. Add a production-grade object-storage adapter and reconciliation for stored objects and database records.
5. Design and implement one connector with explicit authentication, sync, deletion, and permission behavior.
6. Add assistant and provider interfaces only after authorized retrieval can be proven end to end.
7. Publish SDKs after the HTTP contract stabilizes.

See the [implementation plan](implementation-plan.md) for milestones, acceptance criteria, and test expectations. A milestone is complete only when its acceptance evidence is recorded; features that do not exist are not represented as complete.

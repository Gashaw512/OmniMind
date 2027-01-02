# Architecture overview

OmniMind is a Python modular monolith with one public FastAPI application and a separately runnable ingestion worker. The worker is a process boundary for independent lifecycle and scaling; it is not a separate service with a separate data model. PostgreSQL is the source of truth for tenant records, document revisions, job state, and keyword search. Redis is used for API rate limiting.

## Implemented system

```mermaid
flowchart LR
  Host[Existing application backend] -->|Bearer scoped API key| API[FastAPI /v1]
  API --> Auth[API-key authentication and route scope checks]
  Auth -->|transaction-local verified key context| RLS[PostgreSQL forced RLS]
  API -->|upload original| Store[Shared local filesystem volume]
  API -->|document version + job + audit in one transaction| DB[(PostgreSQL)]
  RLS --> DB
  Worker[Ingestion worker] -->|restricted lease claim| DB
  Worker -->|job-bound tenant context| RLS
  Worker -->|read version original| Store
  Worker -->|extract, normalize, chunk| DB
  Host -->|keyword search| API
  API -->|authorized full-text query| DB
  API --> Redis[(Redis rate limiter)]
```

Solid nodes and edges describe the current implementation. PostgreSQL 16 with pgvector and Redis are configured in Compose; the local integration suite has been exercised against PostgreSQL 18, while the pinned Compose image and Redis-backed test still need a successful CI run.

## Ingestion flow

1. The API authenticates the bearer key, checks `knowledge:write`, and checks the target knowledge base is visible within the key's organization/workspace boundary.
2. It validates the supported extension, size, and basic PDF/Office signature, computes a checksum, and writes the original to the local object store under an opaque organization-prefixed path.
3. In one PostgreSQL transaction it inserts or updates the logical document, creates an immutable-content document version, inserts an ingestion job, and records an audit event. Upload returns `202` with the logical document's current processing state.
4. The worker claims one queued or expired job through a migration-owned PostgreSQL function using `FOR UPDATE SKIP LOCKED`. The function returns the job and tenant scope; the worker establishes transaction-local context for that claimed job.
5. The worker extracts PDF, DOCX, TXT, Markdown, CSV, or XLSX text, normalizes it, writes chunks tied to that document version, and marks the version complete. Only successful processing publishes a newer current version. A failed replacement leaves the previous completed version searchable.
6. Retry state, attempts, lease timestamps, and errors remain in PostgreSQL. Redis does not store ingestion state.

## Retrieval flow

The caller must have `search:read`. PostgreSQL full-text search matches completed chunks from the document's published current version. API-key organization and optional workspace scope are enforced through forced RLS, and the API can further narrow by knowledge-base IDs. Results include the source document ID, knowledge-base ID, filename, chunk ID, chunk index, matched text, and PostgreSQL rank.

This is retrieval evidence, not a generated response. There is no embedding generation, vector search, hybrid ranking, assistant binding, LLM call, citation-validation service, or chat API yet.

## Identity and permission boundary

The API key authenticates the organization/workspace application and remains the required `Authorization` credential. An optional `X-OmniMind-User-Token` is verified against server-configured OIDC-compatible issuer/JWKS settings and bound to the API key's organization and stable application ID. Its subject is mapped to an explicitly linked, active user with organization membership. Requests without a user token retain current behavior; an invalid supplied token is rejected.

This identity context does not yet change document visibility. API scopes and RLS still authorize current reads and keyword search at organization/workspace scope. Group membership, document grants, knowledge-base access modes, and user-level retrieval enforcement remain future work. Client-supplied user IDs and unverified claims are not accepted as identity. Configuration and linking details are in [verified user identity](../security/user-identity.md).

## Planned extension points

```mermaid
flowchart LR
  Host[Existing identity and authorization system] -. signed server context .-> Policy[Planned trusted auth-context and policy boundary]
  Policy -. authorize before results .-> Retrieval[Current keyword retrieval, later hybrid retrieval]
  Sources[Planned website, database, and REST connectors] -.-> Ingest[Current document ingestion boundary]
  Retrieval -. authorized evidence .-> Assistant[Planned assistant runtime]
  Assistant -.-> Gateway[Planned provider-independent model gateway]
  Assistant -. validated provenance .-> Citations[Planned grounded answers and citations]
```

These dashed components are roadmap work, not current interfaces. They should be added behind the API and existing package boundaries without making PostgreSQL, the current API, or self-hosted deployments depend on a frontend. See [module boundaries](modules.md), the [security model](../security/model.md), and the [roadmap](../project/roadmap.md).

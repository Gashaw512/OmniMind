# Module boundaries

| Module | Responsibility | Current state |
| --- | --- | --- |
| `apps/api` | FastAPI routes, API-key auth dependency, public schemas | Organization/workspace/key lifecycle, knowledge bases, versioned document upload, status, and keyword search |
| `packages/core` | Configuration, SQLAlchemy base, tenant transaction context, rate limiting | Implemented |
| `packages/identity` | Organizations, users, memberships, API keys, workspaces, knowledge models, document versions, ingestion jobs | Implemented foundation; users and memberships have no sign-in or administration APIs |
| `packages/knowledge` | File validation, extraction, normalization, chunking, local object store | Implemented document pipeline; filesystem is the only object-store adapter |
| `apps/worker` | Durable job polling, leasing, retry, tenant-bound processing | Implemented as a separately runnable process in the modular monolith |
| Assistant runtime / model gateway / SDKs | Provider-independent answers and client packages | Planned; no implementation yet |

## Authorization boundary

The implemented authorization identity is a scoped API key. Route scope checks run before the requested operation; PostgreSQL RLS constrains tenant rows to the key's organization and, for workspace-bound keys, that workspace. This protects organization/workspace boundaries and key capabilities.

The current API does not accept trusted end-user identity, group membership, or document-level ACL context. A host application can authenticate a user before calling OmniMind, but today it cannot pass that user's authorization boundary into OmniMind retrieval. Until a trusted authorization-context interface is implemented, integrations must not use a broad organization key to answer user-specific questions over documents with different access rules.

Future auth-context and policy modules should be introduced at the API boundary and enforced before retrieval results are returned or supplied to any model. Existing external identity providers should remain authoritative; OmniMind should verify a server-to-server authorization assertion rather than require the host application to replace its identity system.

HTTP handlers use schemas and SQLAlchemy sessions; future business services should not depend on FastAPI types.


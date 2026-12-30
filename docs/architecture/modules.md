# Module boundaries

| Module | Responsibility | Current state |
| --- | --- | --- |
| `apps/api` | FastAPI routes, auth dependency, public schemas | Organizations, workspaces, API keys, knowledge bases, documents, and keyword search |
| `packages/core` | Configuration, SQLAlchemy base, tenant transaction context, rate limiting | Implemented |
| `packages/identity` | Organizations, users, memberships, API keys, workspaces, knowledge models | Implemented foundation; user-session and membership administration are absent |
| `packages/knowledge` | File extraction, normalization, chunking, local object store | Implemented initial document slice; no durable worker or connectors |
| Assistant runtime / model gateway / SDKs | Provider-independent answers and client packages | Planned; no implementation yet |

HTTP handlers use schemas and SQLAlchemy sessions; future business services should not depend on FastAPI types.


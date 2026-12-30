# Module boundaries

| Module | Responsibility | Current state |
| --- | --- | --- |
| `apps/api` | FastAPI routes and public schemas | Organization and workspace endpoints |
| `packages/core` | Configuration, SQLAlchemy base, tenant transaction context | Implemented |
| `packages/identity` | Organizations, users, memberships, API keys, workspaces | Initial implementation |
| ingestion / retrieval / intelligence | Future interfaces and implementations | Not created until a vertical slice is ready |

HTTP handlers use schemas and SQLAlchemy sessions; future business services should not depend on FastAPI types.


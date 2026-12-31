# API endpoints

All routes use `/v1`. FastAPI publishes OpenAPI at `/v1/openapi.json` and interactive docs at `/v1/docs`.

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| GET | `/health` | None | Process health |
| GET | `/ready` | None | Database and Redis readiness |
| POST | `/organizations` | Bootstrap header | Atomic org, owner membership, audit record, and initial key creation |
| GET | `/organizations` | Bearer key + `organizations:read` | Read authenticated organization |
| GET | `/organizations/{id}` | Bearer key + `organizations:read` | Read authenticated organization; other IDs return 404 |
| POST | `/workspaces` | Bearer key + `workspaces:write` | Create a workspace in the authenticated organization |
| GET | `/workspaces` | Bearer key + `workspaces:read` | List workspaces in the key's tenant and workspace scope |
| GET | `/workspaces/{id}` | Bearer key + `workspaces:read` | Read accessible workspace |
| POST | `/api-keys` | Bearer key + `api_keys:manage` | Create a scoped key; returns secret once |
| GET | `/api-keys` | Bearer key + `api_keys:manage` | List key metadata without digests or secrets |
| POST | `/api-keys/{id}/rotate` | Bearer key + `api_keys:manage` | Revoke and replace a key atomically |
| DELETE | `/api-keys/{id}` | Bearer key + `api_keys:manage` | Revoke key |
| POST | `/knowledge-bases` | Bearer key + `knowledge:write` | Create an organization/workspace knowledge base |
| GET | `/knowledge-bases` | Bearer key + `knowledge:read` | List knowledge bases in the key's scope |
| POST | `/knowledge-bases/{id}/documents` | Bearer key + `knowledge:write` | Upload a supported file; processing is queued |
| GET | `/knowledge-bases/{id}/documents` | Bearer key + `knowledge:read` | List documents and processing states |
| GET | `/documents/{id}` | Bearer key + `knowledge:read` | Read document processing state |
| GET | `/documents/{id}/versions` | Bearer key + `knowledge:read` | List immutable uploaded versions |
| POST | `/documents/{id}/reindex` | Bearer key + `knowledge:write` | Queue a new processing generation for the latest version |
| DELETE | `/documents/{id}` | Bearer key + `knowledge:write` | Remove document and indexed chunks |
| POST | `/retrieval/search` | Bearer key + `search:read` | Search completed document chunks with PostgreSQL full-text search |

Uploads accept an optional multipart `document_id` to add a version to an existing logical document. Processing is handled by the PostgreSQL-backed worker. Collections are currently small and unpaginated. Search returns ranked evidence chunks with document IDs and filenames; it does not generate answers. Pagination is required as organization data expands. See [document ingestion](../knowledge-sources/documents.md) for file support and processing behavior.


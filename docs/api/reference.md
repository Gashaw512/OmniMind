# API reference

All routes are under `/v1`. A running API publishes the OpenAPI document at `/v1/openapi.json` and Swagger UI at `/v1/docs`.

## Authentication

Organization creation uses the server-configured `OMNIMIND_BOOTSTRAP_API_KEY` in the `X-OmniMind-Bootstrap-Key` header. The response includes the initial API-key secret once. Use that key to create a narrower integration key, then store the returned secret securely. Normal requests send `Authorization: Bearer <key>`.

Keys have scopes and may be restricted to a workspace. They expire, can be revoked, and can be rotated. Each key lineage has a stable `application_id`. An optional verified user token may be sent in `X-OmniMind-User-Token`; the application key remains required in `Authorization`. Without a user token, current behavior is unchanged. An invalid supplied user token returns 401. User identity is not yet used to restrict document access. See [verified user identity](../security/user-identity.md), the [identity demo](../guides/identity-demo.md), and the [security model](../security/model.md).

## Routes

| Method | Path | Access | Description |
| --- | --- | --- | --- |
| GET | `/v1/health` | Public | Process health |
| GET | `/v1/ready` | Public | PostgreSQL and Redis readiness |
| POST | `/v1/organizations` | Bootstrap key | Create an organization, owner, membership, audit event, and initial API key |
| GET | `/v1/organizations` | `organizations:read` | Read the authenticated organization |
| GET | `/v1/organizations/{id}` | `organizations:read` | Read the authenticated organization by ID |
| POST | `/v1/workspaces` | `workspaces:write` | Create a workspace |
| GET | `/v1/workspaces` | `workspaces:read` | List accessible workspaces |
| GET | `/v1/workspaces/{id}` | `workspaces:read` | Read an accessible workspace |
| POST | `/v1/api-keys` | `api_keys:manage` | Create a scoped key; secret returned once |
| GET | `/v1/api-keys` | `api_keys:manage` | List key metadata |
| POST | `/v1/api-keys/{id}/rotate` | `api_keys:manage` | Revoke and replace a key atomically |
| DELETE | `/v1/api-keys/{id}` | `api_keys:manage` | Revoke a key |
| POST | `/v1/knowledge-bases` | `knowledge:write` | Create a knowledge base |
| GET | `/v1/knowledge-bases` | `knowledge:read` | List accessible knowledge bases |
| POST | `/v1/knowledge-bases/{id}/documents` | `knowledge:write` | Upload a supported document and queue processing |
| GET | `/v1/knowledge-bases/{id}/documents` | `knowledge:read` | List documents and processing status |
| GET | `/v1/documents/{id}` | `knowledge:read` | Read document status |
| GET | `/v1/documents/{id}/versions` | `knowledge:read` | List document versions |
| POST | `/v1/documents/{id}/reindex` | `knowledge:write` | Queue reprocessing |
| DELETE | `/v1/documents/{id}` | `knowledge:write` | Delete a document and its searchable chunks |
| POST | `/v1/retrieval/search` | `search:read` | Search completed document chunks with PostgreSQL full text |

Uploads use multipart form data with a `file` field. An optional `document_id` can add a new version to a logical document. Collections are currently unpaginated. Search returns ranked chunks and source metadata, not a generated answer. File support and processing behavior are documented in the [document guide](../guides/documents.md).

## Errors

Errors use a consistent JSON envelope and include the request correlation ID, also returned as `X-Request-ID`:

```json
{
  "error": {"code": "http_401", "message": "Invalid or inactive API key"},
  "request_id": "3a4d..."
}
```

Typical status codes are `401` for invalid credentials, `403` for missing scopes, `404` for inaccessible resources, `422` for invalid input, `429` for rate limits, and `503` when a required service is unavailable. Internal failures return a generic `500` response without database details.


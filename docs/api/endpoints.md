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

Collections are currently small and unpaginated. Pagination is required as organization data expands.


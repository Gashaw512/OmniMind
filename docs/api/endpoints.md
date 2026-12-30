# API endpoints

All routes use `/v1`. FastAPI publishes OpenAPI at `/v1/openapi.json` and interactive docs at `/v1/docs`.

| Method | Path | Authentication | Purpose |
| --- | --- | --- | --- |
| GET | `/health` | None | Process health |
| GET | `/ready` | None | Database readiness |
| POST | `/organizations` | Bootstrap header | Create organization, owner membership, and initial API key |
| GET | `/organizations` | Organization API key | List the authenticated organization |
| GET | `/organizations/{id}` | Organization API key | Read the authenticated organization |
| POST | `/workspaces` | Organization API key | Create workspace in the authenticated organization |
| GET | `/workspaces` | Organization API key | List workspaces for authenticated organization |
| GET | `/workspaces/{id}` | Organization API key | Read workspace within authenticated organization |

Pagination and common error envelopes will be introduced as collection endpoints grow.


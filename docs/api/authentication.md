# Authentication and API keys

Set `OMNIMIND_BOOTSTRAP_API_KEY` on the server. Send it as `X-OmniMind-Bootstrap-Key` to create an organization. The API uses the restricted bootstrap database role and an atomic provisioning function. The response contains an `omni_v1_...` API key secret exactly once.

API keys contain a UUID identifier and 256-bit random secret. The server stores only an HMAC-SHA-256 digest made with `OMNIMIND_API_KEY_PEPPER`; the pepper is independent of PostgreSQL and must be at least 32 random bytes. Send keys as `Authorization: Bearer <key>`. Do not put them in browser code or logs.

Keys have organization ownership, a set of scopes, optional workspace restriction, expiry, revocation, and last-use metadata. Created keys expire within 1–365 days (90 by default). A caller can grant only scopes it already has. `POST /v1/api-keys/{id}/rotate` atomically revokes the old key and creates a replacement with the same access boundary. The replacement secret is returned once. `DELETE /v1/api-keys/{id}` revokes a key immediately.

The HMAC digest is checked through a narrow database function; runtime does not perform a global table scan to discover the organization. RLS revalidates the active key context for each database transaction.


# Security architecture

The current API accepts a high-entropy bootstrap credential only for initial organization creation. It returns a one-time organization API key; only its SHA-256 hash is persisted. Subsequent organization and workspace requests require that key. API route identifiers are checked against the organization resolved from the credential, and PostgreSQL RLS scopes tenant-owned reads and writes with transaction-local context.

The migration enables and forces RLS for organizations, memberships, and workspaces. The API database role must not have `BYPASSRLS`; the Compose role is table owner, so `FORCE ROW LEVEL SECURITY` is important. The API's organization insert policy is intentionally broad at the database layer because the HTTP endpoint validates the bootstrap credential; production hardening should separate migration and runtime roles.

This is not yet a complete production security system. Key scopes and rotation, user authentication, rate limiting, audit events, connector policy, and PostgreSQL RLS integration tests remain planned. Retrieved content handling becomes relevant when ingestion and retrieval are implemented.


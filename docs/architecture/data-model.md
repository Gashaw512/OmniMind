# Initial data model

The current schema also includes organization/workspace-owned `knowledge_bases`, `documents`, and `document_chunks`. Documents carry a content checksum, opaque tenant-prefixed object key, processing status, and error summary. Chunk rows reference documents with composite organization-aware foreign keys. All three tables use forced RLS. Document version history and generalized `knowledge_sources` are not yet implemented.

The migrations create organizations, tenant-owned users, memberships, workspaces, API keys, and audit events. Primary keys are UUIDs. Memberships are unique per organization and user; workspace slugs are unique within an organization. Every tenant-owned row carries `organization_id`.

Composite foreign keys bind membership to a user in the same organization, API-key workspace scope to a workspace in the same organization, and audit actors to keys in the same organization. PostgreSQL RLS is enabled and forced for every current tenant-owned table. RLS resolves the tenant from the active API-key ID and HMAC digest set transaction-locally by the API; a client-supplied organization identifier is not trusted.

Legacy user rows with memberships in multiple organizations are split into one tenant-owned user per organization by migration 0002. Orphan users cause the migration to fail and require operator reconciliation. Legacy API keys stored using unkeyed SHA-256 are revoked by migration 0002 because their original secrets cannot be migrated safely.


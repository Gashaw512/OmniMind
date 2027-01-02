# Initial data model

The current schema includes organization/workspace-owned `knowledge_bases`, stable logical `documents`, immutable-content `document_versions`, durable `ingestion_jobs`, and version-scoped `document_chunks`. Versions retain checksums, file metadata, opaque tenant-prefixed object keys, processing state, and generation numbers. A database trigger prevents updates to version identity and content metadata while allowing processing state to change. Composite foreign keys preserve tenant and document relationships. These tables use forced RLS; generalized `knowledge_sources` are not yet implemented.

The migrations create organizations, tenant-owned users, memberships, workspaces, API keys, external user identity links, and audit events. Users have an operator-managed active flag. API-key records carry a stable `application_id` across rotation; a new key lineage receives a new application ID. External identities are linked by organization, issuer, and subject, not email. Primary keys are UUIDs. Memberships are unique per organization and user; workspace slugs are unique within an organization. Every tenant-owned row carries `organization_id`.

Composite foreign keys bind membership to a user in the same organization, API-key workspace scope to a workspace in the same organization, and audit actors to keys in the same organization. PostgreSQL RLS is enabled and forced for every current tenant-owned table. RLS resolves the tenant from the active API-key ID and HMAC digest set transaction-locally by the API; a client-supplied organization identifier is not trusted.

Legacy user rows with memberships in multiple organizations are split into one tenant-owned user per organization by migration 0002. Orphan users cause the migration to fail and require operator reconciliation. Legacy API keys stored using unkeyed SHA-256 are revoked by migration 0002 because their original secrets cannot be migrated safely.


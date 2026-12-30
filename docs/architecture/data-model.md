# Initial data model

The first migration creates organizations, users, memberships, workspaces, and API keys. Primary keys are UUIDs. Memberships are unique per organization and user; workspace slugs are unique within an organization. Tenant-owned rows carry `organization_id` and use composite uniqueness where later composite foreign keys need an organization-aware target.

PostgreSQL RLS is enabled and forced for organizations, memberships, and workspaces. The API binds `omnimind.organization_id` transaction-locally after authenticating an API key. API key lookup is global by its hash so the tenant can be discovered; the secret is never stored in plaintext.


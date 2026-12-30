# ADR-003: Tenant isolation

- **Status:** Accepted
- **Decision:** tenant-owned rows include organization ownership, APIs derive the tenant from an authenticated credential, and PostgreSQL RLS provides a database enforcement layer.
- **Reason:** client-supplied tenant identifiers are not an authorization source.
- **Consequences:** tenant context must be transaction-local and set after credential resolution. Runtime and migration roles need separate privileges before production.


# Self-hosted deployment

Self-hosting uses the same application code as a future hosted service. Compose is a development and test stack, not a production hardening profile.

For a deployment, provision separate database logins for runtime and migration using a DBA-controlled setup. Keep migration credentials out of API/worker environments. Keep bootstrap credentials separate from runtime, store all DB passwords and the HMAC pepper in a secret manager, and use TLS for database, Redis, and public API traffic.

Run Alembic as `omnimind_migrator` during a controlled release step. Start API processes only with `omnimind_runtime` and the restricted bootstrap DSN required by organization creation. Ensure the runtime role remains non-owner and has no `BYPASSRLS`, `CREATEROLE`, `CREATEDB`, or schema `CREATE` privilege.

Before a production claim, verify PostgreSQL RLS tests against the exact database major version and role provisioning, configure Redis high availability and trusted proxy boundaries, rotate bootstrap and HMAC secrets under a documented runbook, and establish backup/restore, monitoring, and audit retention procedures.


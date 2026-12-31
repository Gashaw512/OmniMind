# Docker Compose operations

The Compose file is for local development and integration testing. It configures PostgreSQL 16 (`pgvector/pgvector:pg16`), Redis 7, a one-shot migration container, the FastAPI service, and a separate ingestion worker. The API and worker share the `omnimind_files` volume. Full verification of this pinned stack remains pending.

## Common commands

Start or rebuild the full stack:

```bash
docker compose up --build --wait -d
```

Inspect services and logs:

```bash
docker compose ps
docker compose logs -f api worker migrate
```

Stop containers while keeping data:

```bash
docker compose down
```

`docker compose down -v` removes the PostgreSQL and uploaded-file volumes. The database initializer creates roles only for a new PostgreSQL volume; do not delete a volume containing data just to rerun initialization.

## Service boundaries

- `migrate` runs Alembic with `omnimind_migrator` and exits after migrations.
- `api` uses `omnimind_runtime` plus the narrowly privileged bootstrap connection; it is not given the migration DSN.
- `worker` uses `omnimind_worker`, claims durable PostgreSQL jobs, and reads originals from the shared file volume.
- `postgres` is the source of truth for tenant data, document versions, jobs, and chunks. `redis` backs API rate limiting, not ingestion state.

Role privileges and the RLS boundary are documented in the [security model](../security/model.md). Integration-test setup and the test database URLs are in [development setup](../development/setup.md). Docker availability and the PostgreSQL 16 image have not been verified in this documentation session.


# Testing

The suite uses pytest. PostgreSQL tenancy, RLS, database-role, version, and worker tests require a real PostgreSQL database migrated to the current Alembic head with the OmniMind roles. SQLite is not a substitute. Follow [development setup](setup.md) for environment loading and commands targeting `omnimind_test`.

## Checks

```bash
ruff format --check .
ruff check .
mypy apps packages
pytest
python -m pip check
```

The PostgreSQL tests verify organization/workspace and search isolation, API-key lifecycle, runtime/bootstrap/test/worker role boundaries, composite foreign keys, transaction-local context, pool reuse and rollback, uploads, version publication, and worker lease recovery. CI provisions PostgreSQL 16 with the pgvector image and Redis, runs migrations as `omnimind_migrator`, then runs the suite. CI test setup fails if required database URLs are missing.

The Redis rate-limit test skips locally when Redis is unreachable; it fails in CI. A local PostgreSQL 18.1 run of the complete current suite reported **25 passed, 1 Redis-dependent skip**. That does not verify the PostgreSQL 16 Compose image or a remote Actions run.

# Testing

The tenancy and worker security tests require real PostgreSQL roles and RLS. They do not use SQLite. Compose creates `omnimind_test`; configure runtime, bootstrap, test, worker, and migration URLs for that database, run `alembic upgrade head` as the migration role, and then run:

```bash
pytest
```

CI waits for PostgreSQL with pgvector and Redis to become healthy, migrates as `omnimind_migrator`, and executes integration tests through runtime/bootstrap/test/worker roles. Required URLs missing in CI fail the tests; Redis readiness is not allowed to silently skip there. Tests cover tenant row and search isolation, worker leases and RLS, role privileges, protected bootstrap, API-key expiry/revocation/rotation/scopes, composite foreign keys, pool reuse, and rollback behavior.

The Redis-backed rate-limit test skips locally if Redis is unreachable and fails in CI. In non-development API environments, Redis failure returns 503 instead of disabling request admission. Use these checks for local code validation:

```bash
ruff format --check .
ruff check .
mypy apps packages
pytest
```


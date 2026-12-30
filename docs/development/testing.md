# Testing

The tenancy security tests require real PostgreSQL roles and RLS. They do not use SQLite. Compose creates `omnimind_test`; configure runtime, bootstrap, test, and migration URLs for that database, run `alembic upgrade head` as the migration role, and then run:

```bash
pytest
```

CI starts PostgreSQL with pgvector and Redis, migrates as `omnimind_migrator`, and executes integration tests through runtime/bootstrap/test roles. Tests cover tenant row isolation, role privileges, protected bootstrap, API-key expiry/revocation/rotation/scopes, composite foreign keys, pool reuse, and transaction rollback behavior.

The Redis-backed rate-limit test is skipped if Redis is unreachable. In non-development API environments, Redis failure returns 503 instead of disabling request admission. Use these checks for local code validation:

```bash
ruff format --check .
ruff check .
mypy apps packages
pytest
```


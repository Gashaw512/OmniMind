# Contributing

Thanks for helping make OmniMind easier to integrate and operate. Start with the [project status](docs/project-assessment/PROJECT_STATUS.md), [roadmap](docs/roadmap/ROADMAP.md), and [governance](GOVERNANCE.md) before taking on a large feature.

## Local workflow

1. Fork and clone the repository, then create a branch from the default branch.
2. Install Python 3.12+ and Docker Compose. Copy `.env.example` to `.env` and replace local secrets.
3. Start dependencies with `docker compose up -d postgres redis`.
4. Install development dependencies with `python -m pip install -e ".[dev]"`.
5. Apply migrations using the migration role. For a local PostgreSQL service with equivalent roles, set `OMNIMIND_MIGRATION_DATABASE_URL` and run `alembic upgrade head`. For the Compose test database, use the migration URL that targets `omnimind_test`.
6. Run `uvicorn apps.api.main:app --reload` for API development, or run `pytest` with the documented PostgreSQL test URLs.
7. Run formatting, lint, and typing checks before opening a pull request.

See [development setup](docs/development/setup.md) and [testing](docs/development/testing.md) for exact commands and common failures.

## Change expectations

- Keep pull requests narrow and explain the user outcome, compatibility impact, and operations impact.
- Add Alembic migrations for schema changes; never modify an already-applied migration.
- Add PostgreSQL tests for tenant-owned behavior. SQLite cannot validate RLS or database-role permissions.
- Preserve host-application authorization. Never trust client-supplied tenant IDs or allow model-generated unrestricted SQL.
- Update docs and changelog when public behavior changes. Do not document unimplemented features.
- Include exact test commands and observed results. Do not report an unrun check as passing.
- Never commit secrets, customer documents, local database files, generated caches, or machine-specific environment paths.

Pull requests are reviewed for correctness, security, tenant boundaries, tests, documentation, and maintainability. Maintainers may ask for a smaller change or decline work that conflicts with the current product focus.


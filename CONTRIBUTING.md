# Contributing

Contributions are welcome. Keep changes focused, preserve tenant boundaries, and update docs when behavior changes.

1. Create an issue describing the problem or proposed change.
2. Add or update focused tests, including tenant isolation checks for tenant-owned behavior.
3. Run `ruff format .`, `ruff check .`, `mypy apps packages`, and `pytest`.
4. Open a pull request with behavior, migration, and operational impact summarized.

Database changes require an Alembic migration. Do not edit applied migrations; add a new revision. Never commit secrets, customer data, or generated local environment files.


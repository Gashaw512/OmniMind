# Development setup

Use Python 3.12+ and Docker Compose. Copy `.env.example` to `.env`, replace each database password, set a unique bootstrap key and 32-byte API-key pepper, then run `docker compose up --build -d`. Compose applies Alembic using the migration-only role before starting the API. See the Docker deployment guide for PostgreSQL test-database setup.


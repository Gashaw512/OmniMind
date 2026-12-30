# Development setup

Use Python 3.12+, Docker Compose, and the commands in the README. Copy `.env.example` to `.env`, set a unique bootstrap key, run `docker compose up -d`, install `.[dev]`, then run `alembic upgrade head` and `uvicorn apps.api.main:app --reload`.


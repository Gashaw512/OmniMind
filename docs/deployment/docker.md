# Docker Compose

`docker compose up -d` starts PostgreSQL with pgvector and Redis for local development. The API currently runs from the host Python environment. Configure the database URL in `.env`, apply Alembic migrations, and start Uvicorn as shown in the README.


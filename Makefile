.PHONY: install up down migrate api test lint format typecheck labels-sync

install:
	python -m pip install -e ".[dev]"

up:
	docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d

down:
	docker compose -f docker-compose.yml -f docker-compose.dev.yml down

migrate:
	alembic upgrade head

api:
	uvicorn apps.api.main:app --reload

test:
	pytest

lint:
	ruff check .

format:
	ruff format .

typecheck:
	mypy apps packages

labels-sync:
	python scripts/sync_github_labels.py


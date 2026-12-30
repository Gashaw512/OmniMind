.PHONY: install up down migrate api test lint format typecheck

install:
	python -m pip install -e ".[dev]"

up:
	docker compose up -d

down:
	docker compose down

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


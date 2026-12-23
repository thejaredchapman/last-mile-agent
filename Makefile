.PHONY: setup data up down test lint eval eval-paid ui

setup:
	uv sync
	@test -f .env || (test -f .env.example && cp .env.example .env || touch .env)

data:
	uv run python -m last_mile.data.generate
	uv run python -m last_mile.data.tickets

up: data
	docker compose up -d --build --wait

down:
	docker compose down

test:
	uv run pytest -q

lint:
	uv run ruff check .
	uv run ruff format --check .

eval:
	uv run python -m last_mile.evals $(EVAL_ARGS)

# Paid runs need the flag passed explicitly: make eval-paid EVAL_ARGS=--allow-paid
# That flag, an API key and a confirmed cost estimate are all required (CLAUDE.md rule 1).
# The default is the cheaper model; use PAID_MODEL=sonnet for the other.
PAID_MODEL ?= haiku
eval-paid:
	uv run $(if $(wildcard .env),--env-file .env) python -m last_mile.evals --paid $(PAID_MODEL) $(EVAL_ARGS)

ui:
	@test -x ui/node_modules/.bin/vite || npm --prefix ui ci
	npm --prefix ui run build
	uv run $(if $(wildcard .env),--env-file .env) python -m last_mile.portal
	uv run $(if $(wildcard .env),--env-file .env) uvicorn last_mile.web:app_from_env --factory --host 127.0.0.1 --port 8081 --no-access-log

.PHONY: stripe
stripe:
	uv run --env-file .env python -m last_mile.apartments

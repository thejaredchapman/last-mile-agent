.PHONY: setup data up down test lint eval eval-paid ui

setup:
	uv sync
	@test -f .env || cp .env.example .env

data:
	uv run python -m last_mile.data.generate
	uv run python -m last_mile.data.tickets

up: data
	docker compose up -d --build --wait

down:
	docker compose --profile demo down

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
	cd ui && npm ci && npm run dev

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
	@echo "make eval is not built yet (milestone M5)." && exit 1

# Paid runs need the flag passed explicitly: make eval-paid EVAL_ARGS=--allow-paid
# That flag, an API key and a confirmed cost estimate are all required (CLAUDE.md rule 1).
eval-paid:
	@echo "make eval-paid is not built yet (milestone M5). Nothing was spent." && exit 1

ui:
	@echo "make ui is not built yet (milestone M5)." && exit 1

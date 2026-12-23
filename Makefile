HOST ?= 127.0.0.1
PORT ?= 8000

.PHONY: help install run lint format format-check typecheck test test-integration pre-commit check

help:
	@echo "Targets:"
	@echo "  make install          - Sync dependencies (uv sync)"
	@echo "  make run              - Run the local FastAPI dev server (uvicorn)"
	@echo "  make lint             - Run Ruff linter (uv run ruff check .)"
	@echo "  make format           - Format code with Ruff (uv run ruff format .)"
	@echo "  make format-check     - Check formatting with Ruff (uv run ruff format --check .)"
	@echo "  make typecheck        - Run mypy in strict mode (uv run mypy --strict app/src)"
	@echo "  make test             - Run unit tests (pytest excluding integration)"
	@echo "  make test-integration - Run integration tests (pytest -m integration)"
	@echo "  make pre-commit       - Run pre-commit hooks on all files"
	@echo "  make check            - Run lint + format-check + typecheck + test"

install:
	uv sync

run:
	PYTHONPATH=app/src uv run uvicorn presentation.main:app --reload --host $(HOST) --port $(PORT)

lint:
	uv run ruff check .

format:
	uv run ruff format .

format-check:
	uv run ruff format --check .

typecheck:
	uv run mypy --strict app/src

test:
	PYTHONPATH=app/src uv run pytest -m "not integration"

test-integration:
	PYTHONPATH=app/src uv run pytest -m integration

pre-commit:
	uv run pre-commit run --all-files

check: lint format-check typecheck test

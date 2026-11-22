# On Windows without make, run the underlying commands directly (see README quick start).
PY ?= .venv/Scripts/python.exe

.PHONY: install test test-unit test-integration lint format check

install:
	$(PY) -m pip install -r requirements-lock.txt
	$(PY) -m pip install -e . --no-deps

test:
	$(PY) -m pytest

test-unit:
	$(PY) -m pytest tests/unit

test-integration:
	$(PY) -m pytest tests/integration tests/regression

lint:
	$(PY) -m ruff check .
	$(PY) -m ruff format --check .

format:
	$(PY) -m ruff check . --fix
	$(PY) -m ruff format .

check: lint test

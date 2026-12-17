PYTHON ?= python3
VENV ?= .venv
PIP := $(VENV)/bin/pip
PY := $(VENV)/bin/python

.PHONY: install test lint benchmark benchmark-tasks viewer sandbox-image

install:
	$(PYTHON) -m venv $(VENV)
	$(PIP) install -U pip
	$(PIP) install -e ".[dev,viewer]"

test:
	$(PY) -m pytest

lint:
	$(VENV)/bin/ruff check src tests benchmark viewer examples
	$(VENV)/bin/ruff format --check src tests benchmark viewer examples

benchmark-tasks:
	$(PY) benchmark/inject_bugs.py --count 30

benchmark:
	$(PY) benchmark/run_benchmark.py --config full

viewer:
	$(VENV)/bin/streamlit run viewer/app.py

sandbox-image:
	docker build -t bughunter-sandbox -f src/bughunter/sandbox/Dockerfile src/bughunter/sandbox

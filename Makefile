PYTHON ?= .venv/bin/python
DBT ?= .venv/bin/dbt
PYTEST ?= .venv/bin/pytest
RUFF ?= .venv/bin/ruff
STREAMLIT ?= .venv/bin/streamlit

.PHONY: setup synthetic ingest simulate dbt dq build test lint app

setup:
	python3 -m venv .venv
	.venv/bin/pip install --upgrade pip
	.venv/bin/pip install -e ".[dev]"

synthetic:
	$(PYTHON) -m rugby_platform.cli generate-synthetic

ingest:
	$(PYTHON) -m rugby_platform.cli ingest

simulate:
	$(PYTHON) -m rugby_platform.cli simulate

dbt:
	cd dbt_project && ../$(DBT) build --profiles-dir .

dq:
	$(PYTHON) -m rugby_platform.cli dq

build:
	$(PYTHON) -m rugby_platform.cli build-all

test:
	$(PYTEST) -v

lint:
	$(RUFF) check src app tests

app:
	$(STREAMLIT) run app/streamlit_app.py

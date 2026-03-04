# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Baku 2.0 is N26's ETL framework for self-service data pipeline creation, execution, and management. It is the central component of the Data Platform DWH infrastructure. Python 3.13, version defined in `src/baku/version.py`.

## Build & Development Commands

All tests and pipelines run **inside Docker containers**. Local dev requires Docker/Colima.

```bash
# Environment setup
cp .env.common .env                    # Copy env vars (use direnv for auto-loading)
make docker-up                         # Build and start all local containers (foreground)
make docker-up-detached                # Start containers in background
make docker-down                       # Stop and clean up containers
make venv                              # Create local virtualenv (for IDE support/linting)

# Running pipelines
make run-pipeline ./pipelines/<path>.yaml

# Testing (all run inside Docker via baku_local container)
make test                              # Run ALL test suites
make test-static                       # Ruff/linting checks
make test-baku-core-unit               # Unit tests with coverage
make test-baku-core-integration        # Integration tests
make test-automation                   # Automation module tests (CSV, Sheets, refactoring)
make test-api                          # FastAPI API tests
make test-helm                         # Helm chart tests (runs locally, not in Docker)
make test-airflow                      # Airflow DAG validation

# Run a specific test file or directory inside Docker
make run-test tests/unit/pipeline/test_pipeline.py

# Linting & formatting
make lint                              # Ruff linter
make format                            # Black formatter (in-place)
make check_format                      # Black dry-run check
make type-check                        # mypy strict type checking

# Dependency management (pip-tools, runs in Docker)
make update-baku-deps                  # Recompile all requirements
make update-baku-deps ARGS="--upgrade-package <pkg>"  # Upgrade specific package
# NEVER edit *requirements.txt directly — only edit .in files in requirements/

# Useful helpers
make connect-dwh                       # psql into local DWH database
make connect-db                        # psql into local baku metadata database
make console                           # Interactive Python shell with baku loaded
```

## Code Quality Configuration

All tool configs live in `pyproject.toml`:
- **Black**: 120 char lines, Python 3.13 target
- **Ruff**: Extended checks (UP, Q, EXE, ICN, LOG, RSE, TID, TC, T10, INT, YTT)
- **isort**: Black profile, first-party = `baku`, `automation`, `api`, `config`, `dag_generator`
- **sqlfluff**: Redshift dialect, 120 char lines, UPPER keywords
- **mypy**: Strict mode (disallow untyped calls/defs/decorators, strict equality)
- **Pre-commit hooks**: Black, Ruff, isort, sqlfluff, end-of-file-fixer, trailing-whitespace, check-yaml

## Architecture

### Core ETL Framework (`src/baku/`)

Pipelines are **declarative YAML files** defining a DAG of jobs with `depends_on` relationships.

- **`pipeline/`** — Pipeline loader and DAG-based orchestrator
- **`jobs/`** — ~30 job types, all implement `JobInterface` (`job_interface.py`). Each job has a `_run()` method. Job types include: `RunSqlJob`, `ExtractMySqlTableJob`, `ExtractPostgresqlTable`, `CopyFileToRedshiftJob`, `RedshiftToFileExportJob`, `ExtractKafkaTopicJob`, etc.
- **`handlers/`** — Reusable resource handlers shared across jobs (database connections, S3 storage, Kafka streams, Salesforce API, Google Sheets, Iceberg, etc.)
- **`scheduler/`** — Pipeline scheduling and CLI argument parsing
- **`state/`** — Job state management
- **`validator/`** — Pipeline YAML schema validation
- **`utils/`** — Shared utilities including buffer implementations (`row_buffer`, `stream_buffer`, `partitioned_buffer`), DAG graph operations, dynamic importing

**Key pattern**: Jobs communicate via the **catalog** — metadata tables in `baku_catalog` schema. A job writes output locations to catalog tables; downstream jobs read from them.

### API Module (`src/api/`)

FastAPI application for pipeline automation. Has its own routers, Pydantic models, and background task management.

### Automation Module (`src/automation/`)

Code generators, workflow handlers, and integrations for CSV extracts and Google Sheets. Has its own test suites under `automation/n26_csv_extracts/tests/` and `automation/n26_google_sheets/tests/`.

### Pipeline Definitions (`pipelines/`)

YAML pipeline configs organized by domain (e.g., `credit-risk/`, `cardops/`, `fincrime/`). Jinja2 SQL templates sit alongside or in `templates/` subdirectories.

### Infrastructure

- **`configs/`** — Per-environment configs: `config_{local,dev_fra,staging_fra,live_fra}.yaml`
- **`db/migration/`** — Flyway database migrations
- **`helm/`** — Kubernetes Helm charts
- **`monitoring/`** — Terraform/Atlantis monitoring configs
- **`mwaa/`** — Apache Airflow/MWAA DAG configuration

## Pipeline Style Guide

- **Folders/files**: kebab-case (`pipelines/credit-risk/credit-risk.yaml`)
- **Pipeline names**: PascalCase with underscores (`Credit_Risk_Import`)
- **Job names**: kebab-case (`create-credit-risk-table`)
- **Templates**: snake_case (`credit_risk_template.jinja2`)
- Region-specific templates go in `templates/eu/` etc.

## N26 Conventions

- **Commit messages**: Must start with Jira ticket (`DWH-123: Description`). Pre-commit hooks auto-prefix from branch name.
- **PR titles**: Must match `[A-Z]+-[0-9]+` Jira ticket pattern (enforced by CI).
- **Branch naming**: `DWH-123-description-of-change`
- **CI/CD**: Jenkins deploys to dev → staging → live. GitHub Actions run PR checks (lint, tests, title validation).
- Avoid linting changes or structural changes outside files where content has changed in the PR.

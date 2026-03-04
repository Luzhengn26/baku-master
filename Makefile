SHELL := /bin/bash

.PHONY: venv clean-pyc

VENV?=.venv
PYTHON=${VENV}/bin/python3

# Application's environment
N26_ENV?=local

# Argon & protobuf
BUILD_DIR=./build
ARGON_DIR=${BUILD_DIR}/argon
GOOGLEAPIS_REPO=git@github.com:googleapis/googleapis.git
GOOGLEAPIS_DIR=${BUILD_DIR}/googleapis
PROTOC_DIR=${BUILD_DIR}/protoc
PROTOC_ZIP=protoc-3.20.3-linux-x86_64.zip


venv: $(VENV)/bin/activate

$(VENV)/bin/activate: requirements/dev-requirements.txt
	@echo "Creating DEV virtual environment..."
	@test -d $(VENV) || python3 -m venv $(VENV)
	@echo "Upgrading pip..."
	@${PYTHON} -m pip install --upgrade pip
	@echo "Installing dependencies..."
	${PYTHON} -m pip install -r requirements/dev-requirements.txt
	@echo "DEV virtual environment ready!"

check_format: venv
	${PYTHON} -m black --check ./src ./tests ./helm

format: venv
	${PYTHON} -m black ./src ./tests ./helm

lint: venv
	${PYTHON} -m ruff check ./src ./tests ./helm

type-check: venv
	${PYTHON} -m mypy ./src

run-test: docker-up-detached
	@if [ -z $(word 2, $(MAKECMDGOALS)) ]; then \
		echo "Please provide Test path"; \
	else \
		docker exec -it baku_local pytest --cov=baku ./$(word 2, $(MAKECMDGOALS)) -s --durations=0; \
	fi

test: test-static test-baku-core-unit test-baku-core-integration test-automation test-api test-helm
	@echo "========================================== All tests finished! =========================================="

test-static: docker-up-detached
	@echo " =========================================== Running Static Tests ============================================"
	docker exec -t baku_local pytest ./tests/static -q;

test-baku-core-unit: docker-up-detached
	@echo "============================================= Running Unit Tests ============================================="
	docker exec -t baku_local pytest --cov=baku ./tests/unit/$(word 2, $(MAKECMDGOALS));

test-baku-core-integration: docker-up-detached
	@echo "========================================= Running Integration Tests ========================================="
	docker exec -t baku_local pytest ./tests/integration/$(word 2, $(MAKECMDGOALS))  -s;

test-automation: test-automation-csv-extracts test-automation-google-sheets test-automation-refactoring
	@echo "========================================== All automation tests finished! =========================================="

test-automation-csv-extracts: docker-up-detached
	docker exec -t baku_local bash -c "echo '============== Running n26_csv_extracts tests ==============' && \
									   pytest automation/n26_csv_extracts/tests --cov=automation.n26_csv_extracts";

test-automation-google-sheets: docker-up-detached
	docker exec -t baku_local bash -c "echo '============== Running n26_google_sheets tests ==============' && \
									   pytest automation/n26_google_sheets/tests --cov=automation.n26_google_sheets";

test-automation-refactoring: docker-up-detached
	docker exec -t baku_local bash -c "echo '============== Running Refactoring Tests ==============' && \
									   pytest automation/tests --cov=automation.generators --cov=automation.handlers --cov=automation.workflows --cov-report term-missing $1";

test-api: docker-up-detached
	@echo "============================================ Running API Tests =============================================="
	docker exec -t baku_local api/bin/test

test-helm:
	@echo "============================================ Running Helm Tests ============================================="
	pytest -svx ./helm/tests -p no:warnings

# Update Baku dependencies using pip-tools in baku container
# 	arguments:
#		$1 - requirements file (without extension)
#		$2 - additional arguments (for example --upgrade to upgrade dependency versions)
define update_baku_deps
	@echo ">>> Installing pip-tools"
	docker exec -t baku_local pip install --quiet --root-user-action=ignore --disable-pip-version-check pip-tools
	@echo ">>> Updating $1 dependencies"
	docker exec -t baku_local pip-compile $2 --quiet --no-allow-unsafe --unsafe-package psycopg2-binary --strip-extras $1.in
	@echo -e "\r\n>>> DON'T FORGET TO SHUTDOWN THE CURRENTLY RUNNING CONTAINER AND REBUILD IT BEFORE RUNNING TESTS WITH THE UPDATED REQUIREMENTS"
endef

update-baku-dev-deps: docker-up-detached
	$(call update_baku_deps,requirements/dev-requirements, $(ARGS))

update-baku-api-deps: docker-up-detached
	$(call update_baku_deps,requirements/api-requirements, $(ARGS))

update-baku-core-deps: docker-up-detached
	$(call update_baku_deps,requirements/core-requirements, $(ARGS))

update-baku-deps: docker-up-detached update-baku-core-deps update-baku-dev-deps update-baku-api-deps

clean: clean-pyc docker-clean
	rm -rf ${VENV}
	rm -rf *.egg-info
	rm -rf mypyhtml

clean-pyc:
	find . -name '*.pyc' -exec rm -f {} +
	find . -name '*.pyo' -exec rm -f {} +
	find . -name '__pycache__' -exec rm -rf {} +
	find . -name '.pytest_cache' -exec rm -rf {} +
	find . -name '.ruff_cache' -exec rm -rf {} +
	find . -name '.mypy_cache' -exec rm -rf {} +
	find . -name '.coverage' -exec rm -rf {} +

docker-clean: docker-down
	docker system prune -f
	docker volume prune -f

# Build the Docker Image for Baku and start all containers to run the application.
docker-up:
	@$(call run_with_dotenv, "docker compose -f docker-compose-local.yaml up --build;", $(force_dotenv));

docker-up-detached:
	@$(call run_with_dotenv, " \
			docker compose -f docker-compose-local.yaml up -d; \
		", $(force_dotenv)); \

docker-down:
	@$(call run_with_dotenv, " \
			docker compose -f docker-compose-local.yaml down --volumes --remove-orphans \
		", $(force_dotenv));

# Airflow Docker targets
docker-up-airflow-detached:
	@$(call run_with_dotenv, " \
		echo 'Starting Airflow stack...'; \
		docker compose -f mwaa/docker-compose.yaml up -d --build; \
		echo ''; \
		echo 'Airflow Web UI will be available at http://localhost:8081'; \
		echo 'Default credentials: admin / admin'; \
		echo ''; \
		echo 'Waiting for Airflow to be healthy...'; \
		timeout 120 sh -c 'until docker exec airflow_local curl -f http://localhost:8080/health > /dev/null 2>&1; \
		do sleep 2; done' && echo 'Airflow is ready!' \
		|| (echo 'Warning: Airflow is not running.. exit 1' \
		&& echo '================== Airflow INIT Logs =================' \
		&& docker container logs airflow_init \
		&& echo '================== Airflow LOCAL Logs =================' \
		&& docker container logs airflow_local \
		&& exit 1); \
	", $(force_dotenv));

docker-down-airflow:
	@$(call run_with_dotenv, " \
		docker compose -f mwaa/docker-compose.yaml down --volumes --remove-orphans; \
	", $(force_dotenv));

test-airflow: docker-up-airflow-detached
	@echo "============================================ Running Airflow Tests =============================================="
	@echo "Waiting for Airflow to be ready..."
	@timeout 120 sh -c 'until docker exec airflow_local curl -f http://localhost:8080/health > /dev/null 2>&1; do sleep 2; done' || (echo "Airflow failed to become healthy" && exit 1)
	# TODO: Implement tests for business logic
	# @echo "Running DAG validation tests..."
	# docker exec -t airflow_local python -m pytest /opt/airflow/dags/baku -v --tb=short || (echo "No tests found in DAGs directory" && exit 1)
	@echo "Checking for DAG import errors..."
	docker exec -t airflow_local airflow dags list-import-errors

build-proto:
	mkdir -p ${BUILD_DIR} && cp -r ../argon ${BUILD_DIR}
	rm -rf ${GOOGLEAPIS_DIR} \
		&& git clone https://github.com/googleapis/googleapis ${GOOGLEAPIS_DIR}

	mkdir -p ${PROTOC_DIR} && \
	protoc \
		--proto_path=${ARGON_DIR}/v2/argon/src/main/proto \
		--proto_path=${GOOGLEAPIS_DIR} \
		--python_out=${PROTOC_DIR} \
		`find ${ARGON_DIR}/v2/argon/src/main/proto -name "*.proto"`

# Helper task to connect to local Data Warehouse.
#
# DWH container should be started with the other docker containers.
# @see: docker-up
#
# @example:
# 	make connect-dwh
#
connect-dwh:
	@docker exec -it dwh_realtime psql -U data_admin -d baku

# Helper task to connect to local provisioned baku db instance.
# This db contains all baku backend infra such as cataloging and logging
# baku db container should be started with the other docker containers.
# @see: docker-up
#
# @example:
# 	make connect-db
#
connect-db:
	@docker exec -it baku_db psql -U master -d baku

# Helper task to enable a pipeline locally.
#
# DWH container should be started with the other docker containers.
# @see: docker-up
#
# @example:
# 	make enable-pipeline Rabobank_Mortgages_Import
#
enable-pipeline:
	@if [ -z $(word 2, $(MAKECMDGOALS)) ]; then echo "Please provide the pipeline name"; exit 1; fi

	@docker exec -it dwh_realtime \
		psql -U data_admin -d baku -c " \
			INSERT INTO baku_metadata.pipeline_control \
				VALUES(CURRENT_TIMESTAMP, '$(word 2, $(MAKECMDGOALS))', 't') \
			ON CONFLICT (pipeline_name) DO \
				UPDATE SET is_active = 't'; \
		"

# Helper task to execute the Baku module and run a pipeline inside
# the docker container.
#
# Baku container should be started with the other docker containers.
# @see: docker-up
#
# Pipeline parameters must be passed as a argument to MakeFile (without dashes)
# and with escaped quotes.
#
# @example:
# 	make run-pipeline ./pipelines/bank/rabobank/load-mortgages-files.yaml
# 		pipeline-parameters='{\"my-job-name\": {\"foo\": \"bar\"}}'
#
run-pipeline:
	@$(call run_with_dotenv, " \
		docker exec -it baku_local \
		python3 -m baku \
		-p $(word 2, $(MAKECMDGOALS)) \
		--environment=$$N26_ENV \
		--region=$$N26_REGION \
		--pipeline-parameters='$(pipeline-parameters)' \
	", $(force_dotenv))

# Helper task to upload local files to Localstack when running locally.
#
# Localstack should be started with the other docker containers.
# @see: docker-up
#
# @example:
#	make upload-to-localstack ./folder/subfolder/sample_file.csv s3://n26-etl-local/@data_uploads/sample_file.csv
#
upload-to-localstack:
	@if [ -z $(shell command -v aws) ]; then echo "Please install awscli." && exit 1; fi
	@if [ -z $(word 2, $(MAKECMDGOALS)) ]; then echo "Missing source" && exit 1; fi
	@if [ -z $(word 3, $(MAKECMDGOALS)) ]; then echo "Missing target" && exit 1; fi

	@$(call run_with_dotenv, " \
		aws \
			--endpoint-url=http://localhost:4566 \
			--region=$$AWS_S3_REGION \
			s3 cp $(word 2, $(MAKECMDGOALS)) $(word 3, $(MAKECMDGOALS)) \
	", $(force_dotenv))


# Opens an interactive shell console with python and loads
# the proper environment configurations.
#
# With the console some commonly used objects will already be initialized and ready to use
# to make ir easier to develop, debug and test internal resources from Baku.
console:
	@docker exec -it baku_local bin/console

# ============================================ IAM Automation ==============================================
IAM_VENV=scripts/iam_automation/.venv
IAM_PYTHON=$(IAM_VENV)/bin/python

iam-venv: $(IAM_VENV)/bin/activate

$(IAM_VENV)/bin/activate: scripts/iam_automation/requirements.txt
	@echo "Creating IAM automation virtual environment..."
	@test -d $(IAM_VENV) || python3 -m venv $(IAM_VENV)
	@$(IAM_PYTHON) -m pip install --upgrade pip --quiet
	@$(IAM_PYTHON) -m pip install -r scripts/iam_automation/requirements.txt --quiet
	@touch $(IAM_VENV)/bin/activate
	@echo "IAM automation venv ready!"

iam-run: iam-venv
	$(IAM_PYTHON) -m scripts.iam_automation.main $(ARGS)

iam-test: iam-venv
	$(IAM_PYTHON) -m pytest scripts/iam_automation/tests/ -v $(ARGS)

iam-format: iam-venv
	$(IAM_PYTHON) -m black --line-length 120 --target-version py313 scripts/iam_automation/
	$(IAM_PYTHON) -m isort --profile black --line-length 120 scripts/iam_automation/

iam-check: iam-venv
	$(IAM_PYTHON) -m black --check --line-length 120 --target-version py313 scripts/iam_automation/
	$(IAM_PYTHON) -m isort --check --profile black --line-length 120 scripts/iam_automation/

# Export variables from .env.common file.
#
# It can be used along with other commands to make it easier to use application's configurations
# whithin Makefile.
#
# Unfortunately this is almost unreadable but it's looking into the program `env` and the .env.common file to
# list the missing environment variables that should be exported.
#
# 	arguments:
# 		$1 - Command to be executed. Required to be a string.
# 		$2 - Option to force use all variables from .env.common, redefining existing variables.
define run_with_dotenv
    if [[ "${2}" =~  "true" ]]; then \
        export $(shell grep -Ev "^#" .env.common | xargs) && eval ${1}; \
    else \
        export $(shell grep -Ev "^#|$(shell env | grep -v "_=" | sed 's/\(.*\)=.*/\1/' | xargs | sed 's/ /\|/g')" .env.common | xargs) && eval ${1}; \
    fi
endef

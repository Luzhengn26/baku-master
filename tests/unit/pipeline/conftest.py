# Python Standard Library
import logging
import os

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.alerts import AlertHandlerInterface
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.secrets import SecretsHandlerInterface


@pytest.fixture
def root_path(mocker):
    return os.path.abspath(__file__ + "/..")


@pytest.fixture
def metadata_handler(mocker):
    return mocker.Mock(spec=RDBHandlerInterface)


@pytest.fixture
def secrets_handler(mocker):
    return mocker.Mock(spec=SecretsHandlerInterface)


@pytest.fixture
def alert_handler(mocker):
    return mocker.Mock(spec=AlertHandlerInterface)


@pytest.fixture
def logger(mocker):
    logger = logging.getLogger("baku.test")
    logger.setLevel(logging.ERROR)

    return logger


@pytest.fixture
def pipeline_config(mocker):
    return {
        "name": "TestPipeline",
        "tags": ["Maintenance"],
        "description": "Test Pipeline",
        "environments": ["EU"],
        "jobs": {
            "test-run-sql": {
                "job_type": "RunSqlJob",
                "depends_on": [],
                "database": {
                    "service_name": "redshift_dwh",
                },
                "params": {"sql_template_paths": ["pipelines/test-pipeline/templates/test-query.sql.jinja2"]},
            }
        },
    }


@pytest.fixture
def env_config(mocker):
    return {
        "service_name": "baku",
        "alerts": {"datadog": {"host": "dd-agent", "port": 8125}},
        "service_version": 2,
        "metadata_service": "baku_db",
        "metadata_schema": "baku_metadata",
        "metadata_control_table": "pipeline_control",
        "metadata_pipeline_table": "pipeline_event_log",
        "metadata_job_table": "job_event_log",
        "metadata_lock_table": "pipeline_locks",
        "pipeline_lock_time_minutes": 60,
        "catalog_schema": "baku_catalog",
        "kinesis_catalog_table": "kinesis_catalog",
        "catalog_mapping_table": "catalog_mapping",
        "redshift_copy_catalog_table": "redshift_copy_catalog",
        "s3_catalog_table": "s3_catalog",
        "api_catalog_table": "api_catalog",
        "rdbms_catalog_table": "rdbms_catalog",
        "environment": "live",
        "region": "fra",
        "aws_region": "eu-central-1",
        "domain": "tech26.de",
        "elk_addr": "devstash.service.consul:5091",
        "log_dir": "/var/log/baku",
        "services": {
            "test_service": {"driver": "test-driver", "host": "test"},
            "test_db_service": {
                "driver": "PostgreSQL",
                "type": "db",
                "host": "test",
                "dbname": "test_db",
                "secret": {
                    "keys_mapping": {"user_key": "user", "password_key": "password"},
                },
            },
            "test_sf_service": {
                "driver": "Salesforce",
                "type": "salesforce",
                "host": "test",
                "secret": {
                    "keys_mapping": {
                        "username": "SF_USER",
                        "password": "SF_PASSWORD",
                        "security_token": "SF_SECURITY_TOKEN",
                        "consumer_key": "SF_CONSUMER_KEY",
                        "consumer_secret": "SF_CONSUMER_SECRET",
                        "host": "SF_HOST",
                    },
                },
            },
            "test_s3": {
                "type": "storage",
                "host": "http://localstack:4566",
                "driver": "AWSS3",
                "params": {},
                "bucket": "n26-etl-test",
                "prefix": "baku",
                "secret": {
                    "keys_mapping": {
                        "cs_access_key_id": "hmac_access_key_id",
                        "cs_secret_access_key": "hmac_secret_access_key",
                    },
                },
            },
        },
    }

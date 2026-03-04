# Python Standard Library
import os
import sys

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.secrets import SecretsHandlerInterface


@pytest.fixture
def int_inf() -> int:
    return sys.maxsize


@pytest.fixture
def root_path(mocker):
    return os.path.abspath(__file__ + "/..")


@pytest.fixture
def env_config():
    """Environment config fixture to be used in all unit tests."""

    return {
        "service_name": "baku",
        "service_version": 2,
        "environment": "test",
        "alerts": {"datadog": {"host": "dd-agent", "port": 8125}},
        "region": "test",
        "aws_region": "eu-central-1",
        "domain": "test",
        "secrets_addr": "test",
        "metadata_control_table": "pipeline_control",
        "metadata_service": "test_service",
        "metadata_schema": "test",
        "metadata_pipeline_table": "test",
        "metadata_job_table": "test",
        "metadata_lock_table": "pipeline_locks",
        "pipeline_lock_time_minutes": 1,
        "catalog_schema": "baku_catalog",
        "kinesis_catalog_table": "kinesis_catalog",
        "catalog_mapping_table": "catalog_mapping",
        "s3_catalog_table": "s3_catalog",
        "redshift_copy_catalog_table": "redshift_copy_catalog",
        "rdbms_catalog_table": "rdbms_catalog",
        "api_catalog_table": "api_catalog",
        "services": {"test_service": {"driver": "test-driver", "host": "test"}},
    }


@pytest.fixture
def secrets_handler(mocker):
    return mocker.Mock(spec=SecretsHandlerInterface)


@pytest.fixture
def metadata_handler(mocker):
    return mocker.Mock(spec=RDBHandlerInterface)

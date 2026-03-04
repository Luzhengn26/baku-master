# Python Standard Library
import logging
import os
from contextlib import contextmanager

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.catalog import CatalogHandler
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.secrets import EnvVarHandler


@pytest.fixture
def env_config():
    """Environment config fixture to be used in all unit tests"""

    return {
        "service_name": "baku",
        "service_version": 2,
        "environment": "test",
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
        "services": {
            "test_service": {"driver": "test-driver", "host": "test"},
            "test_db_service": {
                "driver": "PostgreSQL",
                "type": "db",
                "host": "test",
                "dbname": "test_db",
                "default_owner": "test_role",
                "secret": {
                    "keys_mapping": {"user_key": "DB_USER", "password_key": "DB_PASSWORD"},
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
                    },
                },
            },
            "test_sftp": {
                "type": "storage",
                "host": "ftp.marketingcloudops.com",
                "port": 22,
                "driver": "SFTP",
                "handler_kwargs": {"timeout": 10},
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
                        "cs_access_key_id": "HMAC_ACCESS_KEY_ID",
                        "cs_secret_access_key": "HMAC_SECRET_ACCESS_KEY",
                    },
                },
            },
        },
    }


@pytest.fixture
def customize_envs():
    @contextmanager
    def _func(custom_envs: dict | None = None):
        """Override environment variables with custom values for the scope of the test
        and set the previous values back again when the test case finishes running.
        """
        custom_envs = {} if custom_envs is None else custom_envs

        try:
            current_envs = {}
            for k, v in custom_envs.items():
                current_envs[k] = os.getenv(k) or v
                os.environ[k] = v

            yield
        finally:
            for k, v in current_envs.items():
                os.environ[k] = v

    return _func


@pytest.fixture
def secrets_handler(mocker):
    return EnvVarHandler()


@pytest.fixture
def metadata_handler(mocker):
    return mocker.Mock(spec=RDBHandlerInterface)


@pytest.fixture
def catalog_handler(mocker):
    return mocker.Mock(spec=CatalogHandler)


@pytest.fixture
def logger(mocker):
    logger = logging.getLogger("baku.test")
    logger.setLevel(logging.ERROR)

    return logger

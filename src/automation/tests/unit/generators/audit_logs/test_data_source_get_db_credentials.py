# Python Standard Library
import os
from unittest import mock

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource
from automation.generators.exceptions import DataSourceCredentialsError


@pytest.mark.parametrize(
    "n26_env, n26_region, domain, test_database, test_user, test_password, expected_credentials",
    [
        (
            "live",
            "fra",
            "tech26.de",
            "test",
            "test_user",
            "test_password",
            {
                "host": "test-live-fra-rds.tech26.de",
                "database": "test",
                "user": "test_user",
                "password": "test_password",
                "port": "5432",
            },
        ),
        (
            "dev",
            "fra",
            "tech26.de",
            "test",
            "test_user",
            "test_password",
            {
                "host": "test-dev-fra-rds.tech26.de",
                "database": "test",
                "user": "test_user",
                "password": "test_password",
                "port": "5432",
            },
        ),
        (
            "local",
            "local",
            "tech26.de",
            "test",
            "test_user",
            "test_password",
            {
                "host": "test-local-local-rds.tech26.de",
                "database": "test",
                "user": "test_user",
                "password": "test_password",
                "port": "5432",
            },
        ),
    ],
)
def test_get_db_credentials_success(
    n26_env, n26_region, domain, test_database, test_user, test_password, expected_credentials
):
    with mock.patch.dict(
        os.environ,
        {
            "TEST_DB_USER": test_user,
            "TEST_DB_PASSWORD": test_password,
        },
    ):
        audit_logs_data_source = AuditLogsDataSource(
            database_name=test_database, schema_name="public", table_name="test"
        )
        audit_logs_data_source.environment = n26_env
        audit_logs_data_source.region = n26_region
        audit_logs_data_source.domain = domain
        output_credentials = audit_logs_data_source._get_db_credentials
    assert output_credentials == expected_credentials


@pytest.mark.parametrize(
    "test_database, test_user",
    [
        (
            "test",
            "test_user",
        )
    ],
)
def test_get_db_credentials_failure(test_database, test_user):
    with mock.patch.dict(
        os.environ,
        {
            "TEST_DB_USER": test_user,
        },
    ):
        audit_logs_data_source = AuditLogsDataSource(
            database_name=test_database, schema_name="public", table_name="test"
        )
        with pytest.raises(DataSourceCredentialsError):
            audit_logs_data_source._get_db_credentials

# Python Standard Library
import os
from unittest import mock

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.exceptions import DataSourceCredentialsError
from automation.generators.salesforce import SalesforceDataSource


@pytest.mark.parametrize(
    "domain, username, password, security_token, consumer_key, consumer_secret,  expected_credentials",
    [
        (
            "",
            "test_user_name",
            "test_password",
            "test_security_token",
            "test_consumer_key",
            "test_consumer_secret",
            {
                "domain": "login",
                "username": "test_user_name",
                "password": "test_password",
                "security_token": "test_security_token",
                "consumer_key": "test_consumer_key",
                "consumer_secret": "test_consumer_secret",
                "version": "53.0",
            },
        ),
        (
            "dev",
            "test_user_name",
            "test_password",
            "test_security_token",
            "test_consumer_key",
            "test_consumer_secret",
            {
                "domain": "dev",
                "username": "test_user_name",
                "password": "test_password",
                "security_token": "test_security_token",
                "consumer_key": "test_consumer_key",
                "consumer_secret": "test_consumer_secret",
                "version": "53.0",
            },
        ),
    ],
)
def test_get_db_credentials_success(
    domain, username, password, security_token, consumer_key, consumer_secret, expected_credentials
):
    with mock.patch.dict(
        os.environ,
        {
            "SF_DOMAIN_PREFIX": domain,
            "SF_USER": username,
            "SF_PASSWORD": password,
            "SF_SECURITY_TOKEN": security_token,
            "SF_CONSUMER_KEY": consumer_key,
            "SF_CONSUMER_SECRET": consumer_secret,
        },
    ):
        salesforce_data_source = SalesforceDataSource(table_name="test")

        output_credentials = salesforce_data_source._get_db_credentials
    assert output_credentials == expected_credentials


@pytest.mark.parametrize(
    "username, password,",
    [
        (
            "test_user_name",
            "test_password",
        ),
    ],
)
def test_get_db_credentials_failure(username, password):
    with mock.patch.dict(
        os.environ,
        {
            "SF_USER": username,
            "SF_PASSWORD": password,
            "SF_CONSUMER_KEY": "",
            "SF_CONSUMER_SECRET": "",
        },
    ):
        salesforce_data_source = SalesforceDataSource(table_name="test")
        with pytest.raises(DataSourceCredentialsError):
            salesforce_data_source._get_db_credentials

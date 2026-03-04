# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import exceptions
from baku.handlers.secrets.secrets_handler import _get_api_secrets, _get_postgres_dsn


def test_postgres_dsn_method():
    secrets = {
        "password": "my_pass",
        "user": "test_admin",
    }
    service_object = {
        "type": "db",
        "host": "pg-host.com",
        "dbname": "baku",
        "driver": "PostgreSQL",
        "params": {},
        "default_owner": "data_admin",
        "secret": {
            "keys_mapping": {"user_key": "user", "password_key": "password"},
        },
    }

    pg_dsn = _get_postgres_dsn(service_object=service_object, secrets=secrets)
    assert pg_dsn == "postgresql://test_admin:my_pass@pg-host.com:5432/baku"


def test_postgres_dsn_method_rfc():
    secrets = {
        "db_password": "my_pass",
        "db_username": "test_admin",
    }
    service_object = {
        "type": "db",
        "host": "pg-host.com",
        "dbname": "baku",
        "driver": "PostgreSQL",
        "params": {},
        "default_owner": "data_admin",
        "secret": {
            "keys_mapping": {"user_key": "db_username", "password_key": "db_password"},
        },
    }

    pg_dsn = _get_postgres_dsn(service_object=service_object, secrets=secrets)
    assert pg_dsn == "postgresql://test_admin:my_pass@pg-host.com:5432/baku"


@pytest.mark.parametrize(
    "test_set",
    [
        # Case when we're getting secrets from the local enviromental variables
        {
            "service_object": {
                "secret": {
                    "keys_mapping": {
                        "username": "SF_USER",
                        "password": "SF_PASSWORD",
                    }
                }
            },
            "secrets": {
                "SF_USER": "xoxo",
                "SF_PASSWORD": "yolo",
            },
            "expected": {
                "username": "xoxo",
                "password": "yolo",
            },
        },
    ],
)
def test_get_api_secrets(mocker, test_set):
    result = _get_api_secrets(test_set["service_object"], test_set["secrets"])
    assert result == test_set["expected"]


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "service_object": {
                "secret": {
                    "keys_mapping": {
                        "username": "SF_USER",
                        "password": "INCORRECT_MAPPING",
                    }
                }
            },
            "secrets": {
                "SF_USER": "xoxo",
                "SF_PASSWORD": "yolo",
            },
        },
    ],
)
def test_get_api_secrets_raises_exception(mocker, test_set):
    with pytest.raises(exceptions.EnvironmentConfigurationError):
        _get_api_secrets(test_set["service_object"], test_set["secrets"])

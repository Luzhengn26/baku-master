# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.secrets import SecretsHandlerInterface


@pytest.fixture
def secrets_handler(mocker):
    return mocker.Mock(spec=SecretsHandlerInterface)


@pytest.fixture
def redshift_dwh(mocker):
    return mocker.Mock(spec=RDBHandlerInterface)


@pytest.fixture
def job_params(mocker):
    return {
        "job_type": "AlterRedshiftTableJob",
        "depends_on": [],
        "redshift": {"type": "service", "service_name": "test_db_service"},
        "params": {},
    }

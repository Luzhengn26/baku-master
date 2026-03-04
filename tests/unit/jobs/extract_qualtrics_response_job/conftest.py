# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.qualtrics import QualtricsHandler
from baku.handlers.secrets import SecretsHandlerInterface


@pytest.fixture
def secrets_handler(mocker):
    return mocker.Mock(spec=SecretsHandlerInterface)


@pytest.fixture
def s3_handler(mocker):
    mock = mocker.Mock(spec=RDBHandlerInterface)
    mock.bucket_name = "qualtrics_test"
    return mock


@pytest.fixture
def qualtrics_handler(mocker):
    return mocker.Mock(spec=QualtricsHandler)


@pytest.fixture
def job_params():
    return {
        "source": {"type": "service", "service_name": "qualtrics_nps"},
        "destination": {"type": "service", "service_name": "test_s3"},
        "params": {
            "input": {},
            "output": {},
        },
    }

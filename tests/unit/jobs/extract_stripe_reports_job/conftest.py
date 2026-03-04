# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.secrets import SecretsHandlerInterface
from baku.handlers.stripe import StripeHandler


@pytest.fixture
def secrets_handler(mocker):
    return mocker.Mock(spec=SecretsHandlerInterface)


@pytest.fixture
def s3_handler(mocker):
    mock = mocker.Mock(spec=RDBHandlerInterface)
    mock.bucket_name = "stripe_test"
    return mock


@pytest.fixture
def stripe_handler(mocker):
    return mocker.Mock(spec=StripeHandler)


@pytest.fixture
def job_params(mocker):
    return {
        "source": {"type": "service", "service_name": "stripe"},
        "destination": {"type": "service", "service_name": "test_s3"},
        "params": {
            "input": {},
            "output": {
                "format": "csv",
                "delimiter": ",",
                "quotechar": '"',
                "header": "false",
                "encoding": "utf8",
                "compression": "gzip",
                "data_level": "level_3",
                "table_name": "test_report",
            },
        },
    }

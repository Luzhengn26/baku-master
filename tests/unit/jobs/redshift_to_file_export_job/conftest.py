# Python Standard Library
import io
import os
from unittest import mock

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.secrets import GPGHandler, SecretsHandlerInterface
from baku.handlers.storage import SFTPHandler, StorageHandlerInterface


@pytest.fixture
def root_path(mocker):
    return os.path.abspath(__file__ + "/../../../../../")


@pytest.fixture
def secrets_handler(mocker):
    return mocker.Mock(spec=SecretsHandlerInterface)


@pytest.fixture
def db_handler(mocker):
    return mocker.Mock(spec=RDBHandlerInterface)


@pytest.fixture
def sftp_handler(mocker):
    file_mock = mock.mock_open()
    file_mock.write = lambda *args: True

    sftp_mock = mocker.Mock(spec=SFTPHandler)
    sftp_mock.open = file_mock
    sftp_mock.transport_logs_stream = io.StringIO()

    return sftp_mock


@pytest.fixture
def storage_handler(mocker):
    file_mock = mock.mock_open()
    file_mock.write = lambda *args: True

    storage_mock = mocker.Mock(spec=StorageHandlerInterface)
    storage_mock.open = file_mock
    storage_mock.default_prefix = "n26-etl-test"
    storage_mock.bucket_name = "Storage_test"

    return storage_mock


@pytest.fixture
def gpg_handler(mocker):
    return mocker.Mock(spec=GPGHandler)


@pytest.fixture
def job_params(mocker):
    return {
        "job_type": "RedshiftToFileExportJob",
        "source": {
            "type": "service",
            "service_name": "test_db_service",
        },
        "destination": {
            "type": "service",
            "service_name": "external_sftp",
        },
        "params": {
            "query": {
                "template": "./tests/unit/jobs/redshift_to_file_export_job/test_render_query.sql.jinja2",
                "variables": {"limit": "10"},
            },
            "data_level": "level_3",
            "on_conflict": "overwrite",
            "upload_path": "data/dwh_exports/dwh_data_%Y_%m_%d.csv",
            "format": {"type": "CSV", "delimiter": ",", "quotechar": '"'},
        },
    }

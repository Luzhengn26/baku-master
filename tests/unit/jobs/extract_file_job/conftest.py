# Python Standard Library
import datetime
from unittest import mock

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.secrets import SecretsHandlerInterface
from baku.handlers.storage import AWSS3Handler, SFTPHandler
from baku.jobs.extract_file_job import ExtractFileJob


@pytest.fixture
def sftp_storage_handler(mocker):
    file_mock = mock.mock_open()
    file_mock.write = lambda *args: True

    sftp_mock = mocker.Mock(spec=SFTPHandler)
    sftp_mock.open = file_mock
    sftp_mock.get_file_hash = lambda *args: "sftp_hash"
    sftp_mock.get_last_modified_timestamp = lambda *args: datetime.datetime(
        2022, 9, 23, 16, 38, 16, tzinfo=datetime.UTC
    )
    return sftp_mock


@pytest.fixture
def aws_storage_handler(mocker):
    file_mock = mock.mock_open()
    file_mock.write = lambda *args: True

    storage_mock = mocker.Mock(spec=AWSS3Handler)
    storage_mock.open = file_mock
    storage_mock.get_etag = lambda val: val["ETag"][1:-1]
    storage_mock.get_file_hash = storage_mock.get_etag
    storage_mock.get_last_modified_timestamp = lambda val: val["LastModified"]
    storage_mock.bucket_name = "Storage_test"
    storage_mock.default_prefix = ""

    return storage_mock


@pytest.fixture
def secrets_handler(mocker):
    return mocker.Mock(spec=SecretsHandlerInterface)


@pytest.fixture
def redshift_dwh(mocker):
    return mocker.Mock(spec=RDBHandlerInterface)


@pytest.fixture
def job_params(mocker):
    return {
        "job_type": "ExtractFileJob",
        "depends_on": [],
        "source": {"type": "service", "service_name": "test_s3"},
        "destination": {"type": "service", "service_name": "test_s3"},
        "params": {
            "max_batch_size": 200,
            "source_url": {"file_template": "", "match_type": "regex", "match_mode": "all"},
            "input": {"encoding": "utf8"},
            "output": {"encoding": "utf8", "data_level": "level_3"},
        },
    }


@pytest.fixture
def extract_file_job(mocker, env_config, secrets_handler, metadata_handler, logger):
    return ExtractFileJob(
        name="extract_file_job_test",
        pipeline_id="pipeline_12345",
        pipeline_name="extract_file_job_test",
        pipeline_lock_key="extract_file_job_test_lock",
        params=None,
        env_config=env_config,
        secrets_handler=secrets_handler,
        metadata_handler=metadata_handler,
        logger=logger,
        pipeline_base_directory="",
        id="job_12345",
    )

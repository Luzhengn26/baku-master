# Python Standard Library
import io
import logging

# Third Party Dependencies
import freezegun
import pytest

# Baku Dependencies
from baku.handlers.catalog import CatalogHandler
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.secrets import SecretsHandlerInterface

freezegun.configure(extend_ignore_list=["multiprocessing"])


@pytest.fixture
def metadata_handler(mocker):
    return mocker.Mock(spec=RDBHandlerInterface)


@pytest.fixture
def secrets_handler(mocker):
    return mocker.Mock(spec=SecretsHandlerInterface)


@pytest.fixture
def db_handler(mocker):
    return mocker.Mock(spec=RDBHandlerInterface)


@pytest.fixture
def storage_handler(mocker):
    class MockStorageHandler:
        def __init__(self, read_data: bytes = b""):
            self.read_data = read_data
            self.writer = mocker.Mock()
            self.read_files = []
            self.written_files = []
            self.default_prefix = "n26-test/"
            self.bucket_name = "Test_Storage"

        def __enter__(self):
            if self.mode == "rb" or self.mode == "wb":
                return io.BytesIO(self.read_data)
            elif self.mode == "r":
                return io.StringIO(self.read_data)
            else:
                return self

        def __exit__(self, exc_type, exc_val, exc_tb):
            pass

        def open(self, path=None, *args, **kwargs):
            self.mode = kwargs.get("mode", "").lower()
            uri = kwargs.get("uri")
            path = uri if uri else path

            if "r" in self.mode and path:
                self.read_files += [path]

            if "w" in self.mode and path:
                self.written_files += [path]

            return self

    storage_mock = MockStorageHandler()
    return storage_mock


@pytest.fixture
def catalog_handler(mocker):
    return mocker.Mock(spec=CatalogHandler)


@pytest.fixture
def logger(mocker):
    logger = logging.getLogger("baku.test")
    logger.setLevel(logging.ERROR)

    return logger


@pytest.fixture
def job_params(mocker):
    return {
        "job_type": "TransformRawFileJob",
        "depends_on": [],
        "source": {"type": "service", "service_name": "baku_s3_streams"},
        "destination": {"type": "service", "service_name": "baku_s3_streams"},
        "params": {
            "source_pipeline_name": "Baku_Local_Test_HTTP_Request_Extract",
            "source_job_name": "extract-stream",
            "source_schema": "raw/v1",
            "destination_schema": "csv/v1",
            "max_files_per_batch": "20",
            "min_records_per_batch": "1000000",
            "max_records_per_batch": "1000000",
            "parallel_files": "1",
            "data_level": "level_3",
            "input": {
                "source_type": "kinesis",
                "format": "protobuf",
                "message": "n26.proto.app.hassium.v1.customer_http_request_pb2.CustomerHttpRequest",
                "fields": [
                    "user_agent",
                    "user_ip",
                    "user_id",
                    "user_locale",
                    "device_token",
                    "method",
                    "path",
                    "time.seconds",
                    "time.nanos",
                ],
            },
            "output": {
                "format": "csv",
                "fields": [
                    "shard_id",
                    "sequence_number",
                    "user_agent",
                    "user_ip",
                    "user_id",
                    "user_locale",
                    "device_token",
                    "method",
                    "path",
                    "time.seconds",
                    "time.nanos",
                    "batch_id",
                ],
                "delimiter": "\t",
                "quotechar": '"',
                "header": "true",
                "encoding": "utf8",
                "compression": "gzip",
            },
        },
    }

# Python Standard Library
from unittest import mock

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.storage import StorageHandlerInterface


@pytest.fixture
def storage_handler(mocker):
    file_mock = mock.mock_open()
    file_mock.write = lambda *args: True

    storage_mock = mocker.Mock(spec=StorageHandlerInterface)
    storage_mock.open = file_mock
    storage_mock.bucket_name = "Storage_test"

    return storage_mock

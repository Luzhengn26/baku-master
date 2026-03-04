# Third Party Dependencies
import pytest
from google.cloud import storage


@pytest.fixture
def fake_gcs_client(mocker):
    return mocker.Mock(spec=storage.Client)


@pytest.fixture
def fake_gcs_bucket(mocker):
    return mocker.Mock(spec=storage.bucket.Bucket)

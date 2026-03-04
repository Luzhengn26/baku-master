# Python Standard Library
from unittest.mock import MagicMock

# Third Party Dependencies
from google.cloud import storage

# Baku Dependencies
from baku.handlers.storage import GCSHandler


def test_list_files(fake_gcs_client, fake_gcs_bucket, mocker):
    handler = GCSHandler(bucket="test_GCS", credentials={})
    handler._client_handler = fake_gcs_client
    handler._bucket_handler = fake_gcs_bucket

    # Mock results
    fake_bucket = storage.bucket.Bucket(client=fake_gcs_client, name="test-bucket")
    fake_blob = storage.blob.Blob("foo/test-blob.csv", fake_bucket)
    fake_gcs_bucket.list_blobs = MagicMock(return_value=[fake_blob])

    # Call method
    results = handler.list(prefix="foo")

    # Test results
    fake_gcs_bucket.list_blobs.assert_called_with(prefix="foo")
    assert results == ["gs://test-bucket/foo/test-blob.csv"]

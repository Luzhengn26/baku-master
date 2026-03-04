# Third Party Dependencies
from google.cloud import storage

# Baku Dependencies
from baku.handlers.storage import GCSHandler


def test_open_file(fake_gcs_client, fake_gcs_bucket, mocker):
    """Test the GCS handler open method"""

    handler = GCSHandler(bucket="test_GCS", credentials={})
    handler._client_handler = fake_gcs_client
    handler._bucket_handler = fake_gcs_bucket

    # Mock results.
    # Simulates a Blob with fake content.
    fake_bucket = storage.bucket.Bucket(client=fake_gcs_client, name="test-bucket")
    fake_blob = storage.blob.Blob("test-blob.csv", fake_bucket)
    test_data = b"blob-content"
    fake_blob._properties["size"] = len(test_data)
    fake_blob.download_as_bytes = lambda **kwargs: test_data

    # We could just test the call to smart_open but in this case we can also
    # mock the `get_blob` method (which is used by smart_open) and make the test
    # a little more complete.
    # UPDATE (MM, 03-06-2024): this makes the test coupled with smart_open implementation. TODO: refactor the test.
    fake_gcs_client.bucket.return_value = fake_bucket
    fake_bucket.get_blob = lambda *args: fake_blob

    file = handler.open(uri="gs://test-bucket/test-blob.csv", mode="rb")
    assert file.read() == test_data

# Python Standard Library
import datetime
import io

# Third Party Dependencies
import botocore.session
import pytest
from botocore.response import StreamingBody
from botocore.stub import ANY, Stubber

# Baku Dependencies
from baku.handlers.storage import AWSS3Handler, StorageFileObject


@pytest.fixture
def s3_list_objects_v2_response():
    """re-usable list objects stubbed response"""
    return {
        "IsTruncated": False,
        "Contents": [
            # for testing Key name sort order <> LastModified order
            {
                "Key": "foo/test3.txt",
                "LastModified": datetime.datetime(2016, 1, 20, 22, 9, tzinfo=datetime.UTC),
                "ETag": '"cccccccccccccccc3333333333333333"',
            },
            {
                "Key": "foo/test2.txt",
                "LastModified": datetime.datetime(2020, 1, 20, 22, 9, tzinfo=datetime.UTC),
                "ETag": '"bbbbbbbbbbbbbbbb2222222222222222"',
            },
            {
                "Key": "foo/test1.txt",
                "LastModified": datetime.datetime(2021, 1, 20, 22, 9, tzinfo=datetime.UTC),
                "ETag": '"aaaaaaaaaaaaaaaa1111111111111111"',
            },
        ],
        "Name": "test-bucket",
        "Prefix": "foo",
        "Delimiter": "",
    }


@pytest.fixture
def s3_head_object_response():
    """re-usable head object stubbed response"""
    return {
        "LastModified": datetime.datetime(2020, 1, 1, 10, 30, 4),
        "ContentLength": 123,
        "ETag": '"abcd123"',
        "Expires": datetime.datetime(2021, 1, 1, 10, 30, 4),
    }


def test_list_files_with_prefix(s3_list_objects_v2_response: dict):
    """Test the list method works to return objects

    boto3 doesn't work well with Mock so we need to use the botocore stubber
    https://botocore.amazonaws.com/v1/documentation/api/latest/reference/stubber.html
    """
    s3 = botocore.session.get_session().create_client("s3")
    stubber = Stubber(s3)
    stubber.add_response(
        method="list_objects_v2",
        service_response=s3_list_objects_v2_response,
        expected_params={"Bucket": "test-bucket", "Prefix": "foo"},
    )
    stubber.activate()
    # only the boto3 s3 client is used in the methods
    # so we only need to pass the s3 client that the stubber uses
    handler = AWSS3Handler(bucket="test-bucket", credentials={})
    handler.client = s3
    results = handler.list(prefix="foo")
    assert results == [
        "s3://test-bucket/foo/test3.txt",
        "s3://test-bucket/foo/test2.txt",
        "s3://test-bucket/foo/test1.txt",
    ]
    stubber.assert_no_pending_responses()


def test_list_files_with_meta_with_prefix(s3_list_objects_v2_response: dict):
    """Test the list_files_with_hashes method works to return objects"""
    s3 = botocore.session.get_session().create_client("s3")
    stubber = Stubber(s3)
    stubber.add_response(
        method="list_objects_v2",
        service_response=s3_list_objects_v2_response,
        expected_params={"Bucket": "test-bucket", "Prefix": "foo"},
    )

    with stubber:
        handler = AWSS3Handler(bucket="test-bucket", credentials={})
        handler.client = s3
        results = handler.list_files_with_meta(prefix="foo")
        assert results == [
            StorageFileObject("s3://test-bucket/foo/test3.txt", "cccccccccccccccc3333333333333333", 1453327740),
            StorageFileObject("s3://test-bucket/foo/test2.txt", "bbbbbbbbbbbbbbbb2222222222222222", 1579558140),
            StorageFileObject("s3://test-bucket/foo/test1.txt", "aaaaaaaaaaaaaaaa1111111111111111", 1611180540),
        ]
        stubber.assert_no_pending_responses()


def test_list_files_with_last_modified_filtering(s3_list_objects_v2_response):
    """Test the list method returns objects with minimum and maximum last modified filters specified"""
    s3 = botocore.session.get_session().create_client("s3")
    stubber = Stubber(s3)
    stubber.add_response(
        method="list_objects_v2",
        service_response=s3_list_objects_v2_response,
        expected_params={"Bucket": "test-bucket", "Prefix": "foo"},
    )
    stubber.activate()
    handler = AWSS3Handler(bucket="test-bucket", credentials={})
    handler.client = s3
    results = handler.list(
        prefix="foo",
        min_mod_timestamp=datetime.datetime(2019, 1, 20, 22, 9),
        max_mod_timestamp=datetime.datetime(2020, 2, 20, 22, 9),
    )
    assert results == ["s3://test-bucket/foo/test2.txt"]
    stubber.assert_no_pending_responses()


def test_list_files_last_modified_filtering_bounds(s3_list_objects_v2_response):
    """
    Test the list method returns objects with minimum and maximum last modified filters specified
    Purpose is to check the filter includes the lower bound and excludes the upper i.e., min <= x < max
    where max is set to the last modified of the newest object and min to the oldest object
    """
    s3 = botocore.session.get_session().create_client("s3")
    stubber = Stubber(s3)
    stubber.add_response(
        method="list_objects_v2",
        service_response=s3_list_objects_v2_response,
        expected_params={"Bucket": "test-bucket", "Prefix": "foo"},
    )
    stubber.activate()
    handler = AWSS3Handler(bucket="test-bucket", credentials={})
    handler.client = s3
    results = handler.list(
        prefix="foo",
        min_mod_timestamp=datetime.datetime(2016, 1, 20, 22, 9),  # LastModified of oldest object
        max_mod_timestamp=datetime.datetime(2021, 1, 20, 22, 9),  # LastModified of newest object
    )
    # newest object excluded because upper bound is not inclusive
    assert results == ["s3://test-bucket/foo/test3.txt", "s3://test-bucket/foo/test2.txt"]
    stubber.assert_no_pending_responses()


def test_get_object_etag(s3_head_object_response):
    """Test method to get object's etag"""
    s3 = botocore.session.get_session().create_client("s3")
    stubber = Stubber(s3)
    stubber.add_response(
        method="head_object",
        service_response=s3_head_object_response,
        expected_params={"Bucket": "test-bucket", "Key": "foo.txt"},
    )
    stubber.activate()
    handler = AWSS3Handler(bucket="test-bucket", credentials={})
    handler.client = s3
    results = handler.get_etag(s3_obj="foo.txt")
    assert results == "abcd123"
    stubber.assert_no_pending_responses()


def test_get_object_last_modified(s3_head_object_response):
    """Test the method to return object's LastModified attribute"""
    s3 = botocore.session.get_session().create_client("s3")
    stubber = Stubber(s3)
    stubber.add_response(
        method="head_object",
        service_response=s3_head_object_response,
        expected_params={"Bucket": "test-bucket", "Key": "foo.txt"},
    )
    stubber.activate()
    handler = AWSS3Handler(bucket="test-bucket", credentials={})
    handler.client = s3
    results = handler.get_last_modified_timestamp(s3_obj="foo.txt")
    assert results == datetime.datetime(2020, 1, 1, 10, 30, 4)
    stubber.assert_no_pending_responses()


def test_object_read():
    """Test the s3 handler open method with mode "r" """
    s3 = botocore.session.get_session().create_client("s3")
    stubber = Stubber(s3)
    test_data = b"abc"
    stubber.add_response(
        method="get_object",
        service_response={
            "Body": StreamingBody(raw_stream=io.BytesIO(test_data), content_length=len(test_data)),
            "LastModified": datetime.datetime(2020, 1, 1),
            "ETag": "string",
            "ContentRange": f"bytes 0-{len(test_data)}/{len(test_data)}",
            "ResponseMetadata": {"RetryAttempts": 0, "HTTPStatusCode": 206},
        },
        expected_params={"Bucket": "test-bucket", "Key": "foo.txt", "Range": "bytes=0-"},
    )
    stubber.activate()
    handler = AWSS3Handler(bucket="test-bucket", credentials={})
    handler.client = s3
    results = handler.open("foo.txt", mode="rb").read()
    assert results == test_data
    stubber.assert_no_pending_responses()


def test_object_write():
    """Test the s3 handler open method with mode "wb" """
    s3 = botocore.session.get_session().create_client("s3")
    stubber = Stubber(s3)
    test_data = b"abc"
    upload_id = "123"
    key = "foo.txt"
    bucket = "test-bucket"
    stubber.add_response(
        method="create_multipart_upload",
        service_response={"Bucket": bucket, "Key": key, "UploadId": upload_id},
        expected_params={"Bucket": bucket, "Key": key},
    )
    stubber.add_response(
        method="upload_part",
        service_response={"ETag": "etag1"},
        expected_params={"Bucket": bucket, "Key": key, "UploadId": upload_id, "Body": ANY, "PartNumber": 1},
    )
    stubber.add_response(
        method="complete_multipart_upload",
        service_response={},
        expected_params={
            "Bucket": bucket,
            "Key": key,
            "UploadId": upload_id,
            "MultipartUpload": {"Parts": [{"ETag": "etag1", "PartNumber": 1}]},
        },
    )
    stubber.activate()
    handler = AWSS3Handler(bucket=bucket, credentials={})
    handler.client = s3
    with handler.open(uri=f"s3://{bucket}/{key}", mode="wb") as f:
        f.write(test_data)
    stubber.assert_no_pending_responses()


def test_delete_object():
    """Test the s3 handler delete method"""
    s3 = botocore.session.get_session().create_client("s3")
    stubber = Stubber(s3)
    stubber.add_response(
        method="delete_object",
        service_response={"DeleteMarker": True},
        expected_params={"Bucket": "test-bucket", "Key": "foo.txt"},
    )
    stubber.activate()
    handler = AWSS3Handler(bucket="test-bucket", credentials={})
    handler.client = s3
    handler.delete("foo.txt")
    stubber.assert_no_pending_responses()

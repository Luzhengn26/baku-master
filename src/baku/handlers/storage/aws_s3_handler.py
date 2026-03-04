# Python Standard Library
import builtins
import operator
import re
from datetime import UTC, datetime
from functools import partial

# Third Party Dependencies
import boto3
from botocore.exceptions import ClientError
from smart_open import open as smart_open

# Baku Dependencies
from baku.exceptions import ResourceQueryError
from baku.handlers.storage import StorageFileObject, StorageHandlerInterface


class AWSS3Handler(StorageHandlerInterface):
    """Implementation of StorageHandlerInterface for AWS S3 buckets.

    Args:
        bucket (str): bucket name
        credentials (dict): dictionary containing credentials specific to AWS S3.
        prefix (str, optional): prefix to filter all bucket objects on. Defaults to "".
        endpoint_url (str, optional): used to override the default AWS endpoint.
            If not passed or None is passed, falls back to
            "https://s3.{endpoint_region}.amazonaws.com".
        endpoint_region (str, optional): custom endpoint region. When using the default value
            for endpoint_url, this is used to format the endpoint region URI. If not passed or
            None is passed, falls back to "eu-central-1".
        handler_kwargs (dict, optional): kwargs to be passed to the underlying boto3's
            `resource()` factory method. Defaults to None.
            https://boto3.amazonaws.com/v1/documentation/api/latest/reference/core/session.html#boto3.session.Session.resource
    """

    driver = "AWSS3"
    uri_scheme = "s3://"
    default_endpoint_url = "https://s3.{endpoint_region}.amazonaws.com"
    default_endpoint_region = "eu-central-1"

    def __repr__(self):
        return (
            f"<{self.__class__.__module__}.{self.__class__.__name__}({self.driver=}, {self.endpoint_url=},"
            f"{self.uri_scheme=}, {self.bucket_name=}, {self.default_prefix=}, id=0x{id(self):x})>"
        )

    def __init__(
        self,
        bucket: str,
        credentials: dict,
        prefix: str = "",
        endpoint_url: str | None = None,
        endpoint_region: str | None = None,
        **handler_kwargs,
    ):
        # initialize common attributes
        self.endpoint_url = endpoint_url or self.default_endpoint_url.format(
            endpoint_region=endpoint_region or self.default_endpoint_region
        )
        self.bucket_name = bucket
        self.default_prefix = prefix
        self.handler_kwargs = handler_kwargs or {}

        # for AWS we may need to pass HMAC keys to be used by smart_open.
        # if not defined here, smart_open will try to get these from the environment variables.
        # only create keys if they exist within `credentials`.
        self.hmac_credentials = {
            k: credentials[k]
            for k in ["aws_access_key_id", "aws_secret_access_key", "aws_session_token"]
            if k in credentials
        }

        # start a boto session and use it to creat an s3 client
        # this is required for correct usage of smart_open
        # https://github.com/RaRe-Technologies/smart_open/blob/90892894d8402a5b403e1d80f92bb47dd4a9d44d/MIGRATING_FROM_OLDER_VERSIONS.rst
        self.session = boto3.Session(**self.hmac_credentials)
        self.client = self.session.client("s3", endpoint_url=self.endpoint_url, **handler_kwargs)

    @staticmethod
    def _dirs_filter(s3_object):
        return s3_object["Key"][-1] != "/"

    @staticmethod
    def _object_filter(s3_object, mod_timestamp, compare_operator):
        return compare_operator(s3_object["LastModified"].astimezone(UTC), mod_timestamp.astimezone(UTC))

    @staticmethod
    def _object_pattern_filter(s3_object, pattern, bucket_name):
        return re.match(pattern, f"{bucket_name}/{s3_object['Key']}")

    def list(
        self,
        prefix: str = "",
        min_mod_timestamp: datetime | None = None,
        max_mod_timestamp: datetime | None = None,
        provide_meta: bool = False,
        regex_pattern: str | None = None,
    ) -> list[dict] | list[str]:
        """List all objects in a bucket, in the form of S3 URIs.

        Always filters on self.default_prefix, and optionally filters further by a
        specified prefix.

        Filters out directory blobs (objects ending with "/").

        Timestamp filter is applied as min_mod_timestamp <= object['LastModified'] < max_mod_timestamp
        """
        prefix = "/".join([x.strip("/") for x in [self.default_prefix, prefix]]).strip("/")
        paginator = self.client.get_paginator("list_objects_v2")
        pages = paginator.paginate(Bucket=self.bucket_name, Prefix=prefix)

        filters = [self._dirs_filter]  # remove dirs
        if min_mod_timestamp is not None:
            filters.append(partial(self._object_filter, mod_timestamp=min_mod_timestamp, compare_operator=operator.ge))
        if max_mod_timestamp is not None:
            filters.append(partial(self._object_filter, mod_timestamp=max_mod_timestamp, compare_operator=operator.lt))
        if regex_pattern is not None:
            filters.append(partial(self._object_pattern_filter, pattern=regex_pattern, bucket_name=self.bucket_name))
        s3_object_uris = []
        for page in pages:
            for s3_object in page.get("Contents", []):
                if all([f(s3_object) for f in filters]):
                    s3_object_uris.append(
                        {
                            **s3_object,
                            "uri": f"{self.uri_scheme}{self.bucket_name}/{s3_object['Key']}",
                        }
                    )
        s3_object_uris.sort(key=lambda obj: obj["LastModified"])

        if provide_meta:
            return s3_object_uris

        return [obj["uri"] for obj in s3_object_uris]

    def trimmed_key(self, key: str) -> str:
        if key.startswith(f"{self.uri_scheme}{self.bucket_name}/"):
            # trim uri_scheme + bucket_name from key
            return key[len(f"{self.uri_scheme}{self.bucket_name}/") :]
        return key

    def head_object(self, s3_obj: dict | str) -> dict:
        try:
            if isinstance(s3_obj, dict):
                return s3_obj
            response = self.client.head_object(Bucket=self.bucket_name, Key=self.trimmed_key(s3_obj))
            return response
        except ClientError as err:
            raise ResourceQueryError(
                f"Unexpected error when querying object '{s3_obj}' object in bucket "
                f"'{self.bucket_name}': {err.args[0]}"
            ) from err

    def list_files_with_meta(
        self,
        prefix: str = "",
        min_mod_timestamp: datetime | None = None,
        max_mod_timestamp: datetime | None = None,
        regex_pattern: str | None = None,
    ) -> builtins.list[StorageFileObject]:
        """List all objects and their hashes in a bucket, in the form of S3 URIs"""
        files_with_meta = []

        for s3_obj in self.list(
            prefix, min_mod_timestamp, max_mod_timestamp, provide_meta=True, regex_pattern=regex_pattern
        ):
            # Append tuple with following structure:
            #   Tuple[<file_obj>::StorageFileObject]
            files_with_meta.append(
                StorageFileObject(
                    file_path=s3_obj["uri"],
                    file_hash=self.get_etag(s3_obj),
                    file_mtime=int(self.get_last_modified_timestamp(s3_obj).timestamp()),
                )
            )
        return files_with_meta

    def get_last_modified_timestamp(self, s3_obj: dict | str) -> datetime:
        """The AWS implementation makes use of boto3's resource API.

        https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/s3.html?highlight=.bucket#S3.Bucket.Object
        """
        return self.head_object(s3_obj)["LastModified"]

    def get_etag(self, s3_obj: dict | str) -> str:
        """The AWS implementation makes use of boto3's resource API.

        https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/s3.html?highlight=.bucket#S3.Bucket.Object
        """
        return self.head_object(s3_obj)["ETag"][1:-1]

    def get_file_hash(self, key: str) -> str:
        return self.get_etag(key)

    def open(
        self,
        uri,
        mode="r",
        buffering=-1,
        encoding=None,
        errors=None,
        newline=None,
        closefd=True,
        opener=None,
        compression="infer_from_extension",
        **kwargs,
    ):
        """Wrap smart_open with proper transport_params for AWS S3 files"""
        # build transport params
        transport_params = {"client": self.client}
        if not re.match(self.uri_scheme, uri):
            uri = "/".join(
                [part for part in [f"{self.uri_scheme}{self.bucket_name}", self.default_prefix, uri] if part]
            )

        return smart_open(
            uri=uri,
            mode=mode,
            buffering=buffering,
            encoding=encoding,
            errors=errors,
            newline=newline,
            closefd=closefd,
            opener=opener,
            compression=compression,
            transport_params=transport_params,
        )

    def delete(self, uri):
        key = re.sub(f"{self.uri_scheme}{self.bucket_name}/", "", uri)
        return self.client.delete_object(Bucket=self.bucket_name, Key=key)

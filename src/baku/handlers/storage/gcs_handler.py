# Python Standard Library
import builtins
import re
from datetime import datetime

# Third Party Dependencies
from google.cloud import storage
from google.cloud.storage.blob import Blob
from google.oauth2 import service_account
from smart_open import open as smart_open

# Baku Dependencies
from baku.exceptions import NotImplementedError, ResourceQueryError
from baku.handlers.storage import StorageFileObject, StorageHandlerInterface


class GCSHandler(StorageHandlerInterface):
    driver = "GCS"
    uri_scheme = "gs://"
    # GCS doesn't seem to have region-specific endpoints - region is inferred from
    # credentials' project_id
    # https://cloud.google.com/storage/docs/request-endpoints
    default_endpoint_url = "https://storage.googleapis.com"
    default_endpoint_region = None

    def __init__(
        self,
        bucket: str,
        credentials: dict,
        prefix: str = "",
        endpoint_url: str | None = None,
        endpoint_region: str | None = None,
        **handler_kwargs,
    ):
        """Implementation of StorageHandlerInterface for GCS buckets.

        Args:
            bucket (str): bucket name
            credentials (dict): dictionary containing credentials specific to GCS.
            prefix (str, optional): prefix to filter all bucket objects on. Defaults to "".
            endpoint_url (str, optional): used to override the default GCS endpoint. If not passed
            or None is passed, falls back to "https://storage.googleapis.com".
            endpoint_region (str, optional): custom endpoint region. Unused for GCS. Defaults to
                None.
            handler_kwargs (dict, optional): kwargs to be passed to the underlying Client's
                client_options. Defaults to None.
                https://googleapis.dev/python/storage/latest/client.html#module-google.cloud.storage.client
        """
        # initialize base class & common attributes
        self.endpoint_url = endpoint_url
        self.bucket_name = bucket
        self.default_prefix = prefix
        self._handler_kwargs = handler_kwargs or {}
        self._credentials = credentials
        self._client_handler = None
        self._bucket_handler = None

        # FIXME: remove this after bug on smart_open is fixed
        # here we temporarily set buffer_size to a large value to cirvumvent a bug in smart_open
        # when downloading Google Cloud Storage files that have decompressive transcoding enabled.
        # the bug occurs because GCS only reports the compressed file size, so smart_open expects
        # the byte stream to end when this compressed file size is reached, thus skipping a
        # large portion of the file's contents.
        #
        # setting buffer_size to a value larger than the decompressed file size will circumvent
        # this.
        # https://cloud.google.com/storage/docs/transcoding
        #
        # we also allow setting buffer_size via configuration to avoid hardcoding.
        #
        # the pop() call here removes buffer_size from self._handler_kwargs, so it's not passed to
        # the underlying client when instantiating storage.Client().
        self.buffer_size = self._handler_kwargs.pop("buffer_size", None)

    @property
    def client_handler(self):
        # Initialize gcloud client
        if self._client_handler is None:
            gcloud_credentials = service_account.Credentials.from_service_account_info(self._credentials)
            self._client_handler = storage.Client(
                project=gcloud_credentials.project_id,
                credentials=gcloud_credentials,
                client_options={"api_endpoint": self.endpoint_url, **self._handler_kwargs},
            )

        return self._client_handler

    @property
    def bucket_handler(self):
        if self._bucket_handler is None:
            self._bucket_handler = self.client_handler.get_bucket(self.bucket_name)

        return self._bucket_handler

    def _uri_path(self, gsc_obj: Blob) -> str:
        return f"{self.uri_scheme}{gsc_obj.bucket.name}/{gsc_obj.name}"

    def list(
        self,
        prefix: str = "",
        min_mod_timestamp: datetime | None = None,
        max_mod_timestamp: datetime | None = None,
        provide_meta: bool = False,
        regex_pattern: str | None = None,
    ) -> list[Blob] | list[str]:
        """List all objects in a bucket, in the form of GCS URIs.

        Always filters on self.default_prefix, and optionally filters further by a
        specified prefix.
        """

        if min_mod_timestamp or max_mod_timestamp:
            raise NotImplementedError("Filtering bucket objects by modified timestamp is not yet implemented for GCS")

        prefix = "/".join([x.strip("/") for x in [self.default_prefix, prefix]]).strip("/")
        gcs_objects = self.bucket_handler.list_blobs(prefix=prefix)

        if regex_pattern is not None:
            gcs_objects = [gcs_obj for gcs_obj in gcs_objects if re.match(regex_pattern, gcs_obj.name)]

        if provide_meta:
            return gcs_objects

        return [self._uri_path(gcs_obj) for gcs_obj in gcs_objects if gcs_obj.name[-1] != "/"]

    def trimmed_key(self, key: str) -> str:
        if key.startswith(f"{self.uri_scheme}{self.bucket_name}/"):
            # trim uri_scheme + bucket_name from key
            return key[len(f"{self.uri_scheme}{self.bucket_name}/") :]
        return key

    def head_object(self, obj_key: str | Blob) -> Blob:
        """The GCS implementation makes use of google.cloud.storage's Buckets & Blob API.

        https://googleapis.dev/python/storage/latest/blobs.html
        """
        if isinstance(obj_key, Blob):
            return obj_key

        blob = self.bucket_handler.get_blob(self.trimmed_key(obj_key))
        if not blob:
            raise ResourceQueryError(f"Object '{obj_key}' not found in bucket '{self.bucket_name}'")

        return blob

    def list_files_with_meta(
        self,
        prefix: str = "",
        min_mod_timestamp: datetime | None = None,
        max_mod_timestamp: datetime | None = None,
        regex_pattern: str | None = None,
    ) -> builtins.list[StorageFileObject]:
        """List all objects and their hashes / mtime in a bucket, in the form of GCS URIs"""
        files_with_meta = []

        for obj_uri in self.list(
            prefix, min_mod_timestamp, max_mod_timestamp, provide_meta=True, regex_pattern=regex_pattern
        ):
            s3_obj = self.head_object(obj_uri)
            # Append tuple with following structure:
            #   Tuple[<file_obj>::StorageFileObject]
            files_with_meta.append(
                StorageFileObject(
                    file_path=self._uri_path(obj_uri),
                    file_hash=self.get_md5_hash(s3_obj),
                    file_mtime=int(self.get_last_modified_timestamp(s3_obj).timestamp()),
                )
            )
        return files_with_meta

    def get_last_modified_timestamp(self, gcs_obj: str | Blob) -> datetime:
        """The GCS implementation makes use of google.cloud.storage's Buckets & Blob API.

        https://google-cloud-python.readthedocs.io/en/0.32.0/storage/blobs.html#google.cloud.storage.blob.Blob
        """
        if isinstance(gcs_obj, Blob):
            return gcs_obj.time_created

        return self.head_object(gcs_obj).time_created

    def get_md5_hash(self, gcs_obj: str | Blob) -> str:
        """The GCS implementation makes use of google.cloud.storage's Buckets & Blob API.

        https://googleapis.dev/python/storage/latest/blobs.html
        """
        if isinstance(gcs_obj, Blob):
            return gcs_obj.md5_hash

        return self.head_object(gcs_obj).md5_hash

    def get_file_hash(self, gcs_obj: str | Blob) -> str:
        return self.get_md5_hash(gcs_obj)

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
        """Wrap smart_open with proper transport_params for GCS S3 files"""

        # build transport params
        # allow the developer to set a large buffer_size until bug on smart_open is fixed
        transport_params = {"client": self.client_handler}
        if self.buffer_size:
            transport_params.update({"buffer_size": self.buffer_size})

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

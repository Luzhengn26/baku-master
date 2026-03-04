# Python Standard Library
import builtins
from abc import ABC, abstractmethod
from datetime import datetime

# Baku Dependencies
from baku.handlers.storage import StorageFileObject


class StorageHandlerInterface(ABC):
    """Interface of a storage handler"""

    @abstractmethod
    def open(self, uri, **kwargs):
        """Wrapper method for smart_open that all cloud storage handlers implement"""
        pass

    @abstractmethod
    def list(
        self,
        prefix: str = "",
        min_mod_timestamp: datetime | None = None,
        max_mod_timestamp: datetime | None = None,
        provide_meta: bool = False,
        regex_pattern: str | None = None,
    ) -> list[str]:
        """List all objects in a storage.

        Always filters on self.default_prefix, and optionally filters further by a
        specified prefix.
        """
        pass

    @abstractmethod
    def list_files_with_meta(
        self,
        prefix: str = "",
        min_mod_timestamp: datetime | None = None,
        max_mod_timestamp: datetime | None = None,
        regex_pattern: str | None = None,
    ) -> builtins.list[StorageFileObject]:
        """List all objects with their hashes and mtime in a storage.

        Always filters on self.default_prefix, and optionally filters further by a
        specified prefix.
        """
        pass

    @abstractmethod
    def get_last_modified_timestamp(self, key: str) -> datetime:
        """Return a bucket object's last modified timestamp.

        key must be either the full object URI, or it's full key,
            - s3://bucket/object/key.ext, or
            - object/key.ext,
        respectively.

        Args:
            key (str): Object key that identifies the object in question

        Returns:
            str: Timestamp of the object's last modified date, according to format.

        Raises:
            ResourceNotFoundError: raised when the object could not be found in the bucket.
        """
        pass

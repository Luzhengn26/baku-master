# Baku Dependencies
from baku import exceptions

# isort: off
from .storage_file_object import StorageFileObject
from .storage_handler_interface import StorageHandlerInterface
from .aws_s3_handler import AWSS3Handler
from .gcs_handler import GCSHandler
from .sftp_handler import SFTPHandler

# isort: on

_handlers = {
    "AWSS3": AWSS3Handler,
    "GCS": GCSHandler,
    "SFTP": SFTPHandler,
}


def get_handler(driver: str, *args, **kwargs) -> StorageHandlerInterface:
    """Resolve a handler name to an instance of that handler's class."""
    try:
        return _handlers[driver](*args, **kwargs)
    except KeyError as exc:
        raise exceptions.IllegalArgumentError(f"Unknown storage driver: {driver}") from exc


__all__ = [
    "StorageHandlerInterface",
    "AWSS3Handler",
    "GCSHandler",
    "SFTPHandler",
    "StorageFileObject",
    "get_handler",
]

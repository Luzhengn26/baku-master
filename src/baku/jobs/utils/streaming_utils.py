# Python Standard Library
from typing import Any


def length_in_bytes(data: Any, n_bytes: int = 8, byteorder: 'Literal["little", "big"]' = "big") -> bytes:  # noqa: F821
    """This function calculates length in bytes for provided object
    : returns length of (encoded) data in 8 bytes
    note: we don't care what the original length is - only the base64 encoded length returned by broker
    """
    return len(data).to_bytes(n_bytes, byteorder=byteorder)


def convert_records_to_raw(records: list[bytes]) -> bytes:
    """
    This function joins all the converted rows together
    """
    return length_in_bytes(records) + b"".join(records)

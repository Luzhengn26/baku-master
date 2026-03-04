# Baku Dependencies
from baku.utils import append_run_time


@append_run_time
def decode(record: bytes) -> tuple[bytes, int]:
    return record

# Python Standard Library
import json

# Baku Dependencies
from baku.utils import append_run_time


@append_run_time
def decode(msg: bytes, **kwargs) -> dict:
    """Decode a bytes sequence as JSON."""
    return json.loads(msg.decode("utf-8"))

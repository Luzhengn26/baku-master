# Python Standard Library
import json
import zlib

# Baku Dependencies
from baku.utils import append_run_time


@append_run_time
def decode(msg: bytes, **kwargs) -> dict:
    """Decode a bytes sequence as JSON from the Teleport shared services events stream."""
    # Events in the teleport shared services stream are compressed with gzip
    msg = zlib.decompress(msg, 16 + zlib.MAX_WBITS)
    decoded = json.loads(msg.decode("utf-8"))

    def _convert_nested_values_to_json(value):
        match value:
            # Attempt to parse strings as JSON
            case str():
                try:
                    parsed = json.loads(value)
                except json.JSONDecodeError:
                    return value
                # Recursively convert the parsed result
                return _convert_nested_values_to_json(parsed)
            case dict():
                # Handle mappings (dict-like)
                return {k: _convert_nested_values_to_json(v) for k, v in value.items()}
            case list():
                # Handle lists
                return [_convert_nested_values_to_json(el) for el in value]
            case _:
                return value

    return _convert_nested_values_to_json(decoded)

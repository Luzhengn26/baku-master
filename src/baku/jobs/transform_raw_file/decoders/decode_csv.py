# Python Standard Library
import csv
import io
import sys

# Baku Dependencies
from baku.exceptions import BakuError
from baku.utils import append_run_time


@append_run_time
def decode(
    msg: bytes,
    delimiter: str,
    nullchar: str,
    quotechar: str,
    quoting: int,
    fields: list[str] | None = None,
    strict_schema: bool = False,
) -> dict:
    """Decode a bytes sequence as CSV.

    @params:
        msg - Bytes sequence to be decoded as UTF-8
        delimiter - The CSV delimiter
    """
    if fields is None:
        fields = []

    # backing up default size
    default_size = csv.field_size_limit()

    # setting column size to max
    new_size = sys.maxsize
    while True:
        try:
            csv.field_size_limit(new_size)
            break
        except OverflowError:
            new_size = int(new_size / 10)

    csv_reader = csv.reader(io.StringIO(msg.decode("utf-8")), delimiter=delimiter, quoting=quoting, quotechar=quotechar)
    row = next(csv_reader)
    decoded = [item.strip() for item in row]

    for i, value in enumerate(decoded):
        # Converts "null" notation to None.
        if value == nullchar:
            decoded[i] = None
    try:
        decoded = dict(zip(fields, decoded, strict=strict_schema))
    except ValueError as exc:
        raise BakuError(
            "Failed to decode a message into CSV line. Check if the number of fields matches the number of values."
        ) from exc

    # reverting back to default size
    csv.field_size_limit(default_size)

    return decoded

# Python Standard Library
import csv
import sys
from collections.abc import Callable
from pathlib import Path

# Baku Dependencies
from baku.exceptions import BakuError
from baku.handlers.storage.storage_handler_interface import StorageHandlerInterface
from baku.logger import BakuLoggerAdapter
from baku.utils import append_run_time


def _preprocess_null_byte(file):
    """Remove NULL byte \x00 from the file"""
    for line in file:
        yield line.replace("\x00", " ")


def read(
    file_uri: str,
    storage_handler: StorageHandlerInterface,
    decoder: Callable,
    batch_id: str,
    logger: BakuLoggerAdapter,
    header: bool = False,
    fields: list[str] | None = None,
    **input_config,
):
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

    encoding = input_config.get("encoding", "utf8")
    with storage_handler.open(file_uri, encoding=encoding, mode="r") as file:
        if input_config.get("ignore_null_byte"):
            file = _preprocess_null_byte(file)

        quotechar = input_config.get("quotechar", '"')
        quoting = input_config.get("quoting", 0)
        delimiter = input_config["delimiter"]
        nullchar = input_config["nullchar"]
        escapechar = input_config.get("escapechar")
        include_source = input_config.get("include_source", False)
        strict_schema = input_config.get("strict_schema", False)

        csv_reader = csv.reader(file, delimiter=delimiter, quoting=quoting, quotechar=quotechar, escapechar=escapechar)
        if header:
            try:
                if fields:
                    next(csv_reader)
                else:
                    fields = next(csv_reader)
            except StopIteration:
                logger.warning(f"File {file_uri} is empty.")

        for line in csv_reader:
            decoded, run_time = _decode(line, nullchar, fields, strict_schema=strict_schema)
            decoded["batch_id"] = batch_id
            if include_source:
                decoded["etl_source_file"] = Path(file_uri).name

            yield decoded, run_time

        # reverting back to default size
        csv.field_size_limit(default_size)


@append_run_time
def _decode(line, nullchar: str, fields: list[str] | None = None, strict_schema: bool = False) -> dict:
    for i, value in enumerate(line):
        # Converts "null" notation to None.
        if value == nullchar:
            line[i] = None
    try:
        decoded = dict(zip(fields, line, strict=strict_schema))
    except ValueError as exc:
        raise BakuError(f"CSV source file doesn't match the schema: {fields}") from exc

    return decoded

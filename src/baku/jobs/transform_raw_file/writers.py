# Python Standard Library
import csv
import re
import time
from collections.abc import Generator

# Baku Dependencies
from baku.handlers.storage.storage_handler_interface import StorageHandlerInterface


def csv_writer(
    storage_handler: StorageHandlerInterface,
    transformed_data: Generator,
    output_path: str,
    fields: list[str] | None,
    batch_id: str,
    compression: bool = False,
    **output_config,
):
    header = output_config.pop("header", False)
    encoding = output_config.pop("encoding", "utf-8")
    timestamp = round(time.time() * 1000)
    output_path += f"/{batch_id}_{timestamp}.csv"
    output_path += ".gz" if compression else ""
    output_path = re.sub(r"([^:])//+", r"\1/", output_path)  # Remove duplicated path separators.
    num_records = 0
    reading_time = 0
    parsing_time = 0
    filtering_time = 0

    with storage_handler.open(output_path, mode="w", newline="", encoding=encoding) as csvfile:
        writer = csv.writer(csvfile, **output_config)

        if header:
            writer.writerow(fields)

        for encoded_row, _reading_time, _filtering_time, _parsing_time in transformed_data:
            writer.writerow(encoded_row)
            num_records += 1
            reading_time += _reading_time
            parsing_time += _parsing_time
            filtering_time += _filtering_time

    metrics = {"reading_time": reading_time, "parsing_time": parsing_time, "filtering_time": filtering_time}
    # TODO return dict with everything
    return output_path, num_records, metrics

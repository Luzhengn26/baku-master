# Python Standard Library
import csv
import hashlib
import json
import re
import time
from collections.abc import Generator
from datetime import timedelta
from functools import partial

# Baku Dependencies
from baku.handlers.storage import StorageHandlerInterface
from baku.utils import PartitionedBuffer, peek_iter


def csv_writer(
    storage_handler: StorageHandlerInterface,
    data_reader: Generator,
    output_path: str,
    batch_id: str,
    compression: bool = True,
    buffer_size: int = 200000000,
    partition_time_limit: int = 5,
    partition_size_limit: int = 50000000,
    partition_count_limit: int = 200000,
    partition_keys: list[str] | None = None,
    nullchar: str = "",
    **output_config,
):
    partition_keys = [] if partition_keys is None else partition_keys
    partitioned_buffer = PartitionedBuffer(
        size_limit=buffer_size,
        partition_time_limit=timedelta(minutes=partition_time_limit),
        partition_size_limit=partition_size_limit,
        partition_count_limit=partition_count_limit,
        auto_flush=True,
    )

    for record in data_reader:
        partitions = [next(iter(record[key].values())) for key in partition_keys]
        partitions += [_get_schema_id(record)]
        partition_key = "|".join(partitions)

        if not partitioned_buffer.has_key(partition_key):  # noqa: W601
            partitioned_buffer.setup_partition(
                partition_key,
                on_flush=partial(
                    _write_csv_file,
                    output_path=output_path,
                    compression=compression,
                    batch_id=batch_id,
                    storage=storage_handler,
                    partitions=partitions,
                    nullchar=nullchar,
                    **output_config,
                ),
            )

        partitioned_buffer.add(partition_key, record)

    partitioned_buffer.flush(force=True)

    results = {}
    for _partition_key, files in partitioned_buffer.results.items():
        for metrics in files:
            file = metrics.pop("file")
            results[file] = metrics

    return results


def _get_schema_id(record: dict) -> str:
    hash_object = hashlib.sha1(json.dumps(sorted(list(record.keys()))).encode("ascii"))
    return hash_object.hexdigest()


def _write_csv_file(
    content: list[dict],
    storage: StorageHandlerInterface,
    output_path: str,
    partitions: str,
    batch_id: str,
    compression: bool,
    header: bool = False,
    encoding: str = "utf-8",
    nullchar: str = "",
    **output_config,
):
    timestamp = round(time.time() * 1000)
    output_path += f"/{'/'.join(partitions)}/{batch_id}_{timestamp}.csv"
    output_path += ".gz" if compression else ""
    output_path = re.sub(r"([^:])//+", r"\1/", output_path)  # Remove duplicated path separators.
    output_path = output_path.encode("unicode_escape", "ignore").decode(
        "utf-8"
    )  # Avoid problems with special characters.

    num_records = 0
    total_size = 0
    with storage.open(output_path, mode="w", newline="", encoding=encoding) as csvfile:
        first_item, content = peek_iter(iter(content))
        writer = csv.DictWriter(csvfile, fieldnames=list(first_item.keys()), **output_config)
        dialect = writer.writer.dialect

        if header:
            writer.writeheader()
            total_size += len(
                dialect.delimiter.join(first_item.keys()).encode("utf-8") + dialect.lineterminator.encode("utf-8")
            )

        for record in content:
            # Serialize record
            for key in record.keys():
                if isinstance(record[key], dict):
                    record[key] = json.dumps(record[key])
                if record[key] is None:
                    record[key] = nullchar

            # Write to CSV
            writer.writerow(record)
            num_records += 1
            total_size += len(
                dialect.delimiter.join(record.values()).encode("utf-8") + dialect.lineterminator.encode("utf-8")
            )

    return {"file": output_path, "count": num_records, "size": total_size}

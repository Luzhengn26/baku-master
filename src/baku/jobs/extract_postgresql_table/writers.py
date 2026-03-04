# Python Standard Library
import csv
import json
import re
import time
from collections.abc import Generator
from datetime import datetime, timedelta
from functools import partial

# Third Party Dependencies
import pytz

# Baku Dependencies
from baku import exceptions
from baku.handlers.storage import StorageHandlerInterface
from baku.utils import PartitionedBuffer

"""
Writer functions for ExtractPostgreSQLTableJob
"""


def csv_writer(
    storage_handler: StorageHandlerInterface,
    data_reader: Generator,
    output_path: str,
    columns: list[str],
    fetch_column: str,
    fetch_column_type: str,
    batch_id: str,
    nullchar: str,
    compression: bool = True,
    buffer_size: int = 200000000,
    partition_time_limit: int = 5,
    partition_size_limit: int = 50000000,
    partition_count_limit: int = 50000,
    partition_keys: list[str] | None = None,
    source_is_provisioned_audit_log: bool = False,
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

    fetch_end_audit_log_migration = dict()

    for record in data_reader:
        # save additional tracking data for migration of `auditing.audit_log_dml` sources to ExtractPostgreSQLAuditLogJob
        # this is the same tracking as the new job but will be stored in an additional catalog column for migration
        if source_is_provisioned_audit_log:
            audit_partition_date = str(record["rev_timestamp"].date())
            if audit_partition_date not in fetch_end_audit_log_migration:
                fetch_end_audit_log_migration[audit_partition_date] = record["event_id"]
            else:
                fetch_end_audit_log_migration[audit_partition_date] = max(
                    fetch_end_audit_log_migration[audit_partition_date], record["event_id"]
                )

        partitions = [record[key] for key in partition_keys]
        partition_key = "|".join(partitions)

        for key in record.keys():
            if isinstance(record[key], dict):
                record[key] = json.dumps(record[key])
            if record[key] is None:
                record[key] = nullchar

        if not partitioned_buffer.has_key(partition_key):  # noqa: W601
            partitioned_buffer.setup_partition(
                partition_key,
                on_flush=partial(
                    _write_csv_file,
                    columns=columns,
                    output_path=output_path,
                    compression=compression,
                    batch_id=batch_id,
                    storage=storage_handler,
                    partitions=partitions,
                    fetch_column=fetch_column,
                    fetch_column_type=fetch_column_type,
                    **output_config,
                ),
            )

        partitioned_buffer.add(partition_key, record)
        partitioned_buffer.flush()

    partitioned_buffer.flush(force=True)

    results = {}
    for _partition_key, files in partitioned_buffer.results.items():
        for metrics in files:
            file = metrics.pop("file")
            results[file] = metrics

    # convert job migration etl_tracking to state format
    fetch_end_audit_log_migration = [{"partition": k, "event_id": v} for k, v in fetch_end_audit_log_migration.items()]
    return results, fetch_end_audit_log_migration


def _sort_dict(dictionary: dict) -> dict:
    sorted_dict = {}
    for key, value in sorted(dictionary.items()):
        sorted_dict[key] = _sort_dict(value) if isinstance(value, dict) else value

    return sorted_dict


def _write_csv_file(
    content: list[dict],
    storage: StorageHandlerInterface,
    columns: list[str],
    output_path: str,
    partitions: str,
    batch_id: str,
    fetch_column: str,
    fetch_column_type: str,
    compression: bool,
    header: bool = False,
    encoding: str = "utf-8",
    **output_config,
):
    timestamp = round(time.time() * 1000)
    output_path += f"/{'/'.join(partitions)}/{batch_id}_{timestamp}.csv"
    output_path += ".gz" if compression else ""
    output_path = re.sub(r"([^:])//+", r"\1/", output_path)  # Remove duplicated path separators.
    output_path = output_path.encode("unicode_escape", "ignore").decode(
        "utf-8"
    )  # Avoid problems with special characters.

    min_value_by_type = {
        "int": 0,
        "integer": 0,
        "bigint": 0,
        "time": pytz.utc.localize(datetime.min),
        "timestamp": datetime.min,
        "timestamptz": pytz.utc.localize(datetime.min),
        "date": pytz.utc.localize(datetime.min),
        "datetime": pytz.utc.localize(datetime.min),
    }
    actual_fetch_end = min_value_by_type.get(fetch_column_type)

    if actual_fetch_end is None:
        raise exceptions.InvalidArgumentError(
            f"Parameter for fetch end calculation does not match. Got fetch_colum_type value: {fetch_column_type}"
        )

    with storage.open(output_path, mode="w", newline="", encoding=encoding) as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=columns, **output_config)

        if header:
            writer.writeheader()

        for record in content:
            actual_fetch_end = max(record[fetch_column], actual_fetch_end)
            writer.writerow(record)

    return {"file": output_path, "actual_fetch_end": actual_fetch_end}


"""
Writer functions for ExtractPostgreSQLAuditLogJob
"""


def csv_writer_audit_log_extract(
    storage_handler: StorageHandlerInterface,
    data_reader: Generator,
    output_path: str,
    columns: list[str],
    batch_id: str,
    nullchar: str,
    compression: bool = True,
    buffer_size: int = 200000000,
    partition_time_limit: int = 5,
    partition_size_limit: int = 50000000,
    partition_count_limit: int = 50000,
    partition_keys: list[str] | None = None,
    **output_config,
):
    partition_keys = [] if partition_keys is None else partition_keys
    try:
        partitioned_buffer = PartitionedBuffer(
            size_limit=buffer_size,
            partition_time_limit=timedelta(minutes=partition_time_limit),
            partition_size_limit=partition_size_limit,
            partition_count_limit=partition_count_limit,
            auto_flush=True,
        )

        etl_tracking = dict()
        for record in data_reader:

            audit_partition_date = str(record["rev_timestamp"].date())
            # check if date is in etl_tracking
            if audit_partition_date not in etl_tracking:
                etl_tracking[audit_partition_date] = record["event_id"]
            else:
                etl_tracking[audit_partition_date] = max(etl_tracking[audit_partition_date], record["event_id"])

            partitions = [record[key] for key in partition_keys]
            partition_key = "|".join(partitions)

            for key in record.keys():
                if isinstance(record[key], dict):
                    record[key] = json.dumps(record[key])
                if record[key] is None:
                    record[key] = nullchar

            if not partitioned_buffer.has_key(partition_key):  # noqa: W601
                partitioned_buffer.setup_partition(
                    partition_key,
                    on_flush=partial(
                        _write_csv_file_audit_log,
                        columns=columns,
                        output_path=output_path,
                        compression=compression,
                        batch_id=batch_id,
                        storage=storage_handler,
                        partitions=partitions,
                        **output_config,
                    ),
                )

            partitioned_buffer.add(partition_key, record)
            partitioned_buffer.flush()

        partitioned_buffer.flush(force=True)

        results = {}
        for _partition_key, files in partitioned_buffer.results.items():
            for metrics in files:
                file = metrics.pop("file")
                results[file] = metrics

        # convert etl_tracking to state format
        etl_tracking = [{"partition": k, "event_id": v} for k, v in etl_tracking.items()]

        return results, etl_tracking
    except Exception as err:
        raise exceptions.BakuError(f"Error extracting data from source: {err}") from err


def _write_csv_file_audit_log(
    content: list[dict],
    storage: StorageHandlerInterface,
    columns: list[str],
    output_path: str,
    partitions: str,
    batch_id: str,
    compression: bool,
    header: bool = False,
    encoding: str = "utf-8",
    **output_config,
):
    timestamp = round(time.time() * 1000)
    output_path += f"/{'/'.join(partitions)}/{batch_id}_{timestamp}.csv"
    output_path += ".gz" if compression else ""
    output_path = re.sub(r"([^:])//+", r"\1/", output_path)  # Remove duplicated path separators.
    output_path = output_path.encode("unicode_escape", "ignore").decode(
        "utf-8"
    )  # Avoid problems with special characters.
    fetch_start = None
    fetch_end = None
    with storage.open(output_path, mode="w", newline="", encoding=encoding) as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=columns, **output_config)
        if header:
            writer.writeheader()
        for record in content:
            # this metadata based on files written to S3 is used for metabase dashboards
            fetch_start = min(fetch_start, record["rev_timestamp"]) if fetch_start else record["rev_timestamp"]
            fetch_end = max(fetch_end, record["rev_timestamp"]) if fetch_end else record["rev_timestamp"]
            writer.writerow(record)
    return {"file": output_path, "fetch_start": fetch_start, "fetch_end": fetch_end}

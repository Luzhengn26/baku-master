"""
First iteration for append only extract from MSSQL database

"""

# Python Standard Library
import csv
import datetime as dt
import json
import re
import time
from collections.abc import Generator, Iterator
from datetime import datetime
from functools import cached_property, partial
from typing import Any
from uuid import uuid4

# Baku Dependencies
from baku import exceptions
from baku.handlers.catalog import CatalogHandler
from baku.handlers.db import MSSQLHandler
from baku.handlers.storage import StorageHandlerInterface
from baku.jobs import JobInterface
from baku.utils import peek_iter
from baku.utils.buffers.partitioned_buffer import PartitionedBuffer


class ExtractMSSQLTableJob(JobInterface):
    DEFAULT_FETCH_CHUNKSIZE: int = 100_000
    type: str = "extract-mssql-table-job"
    schema: dict = {
        "$id": "extract-mssql-table-job",
        "properties": {
            "job_type": {
                "const": "ExtractMSSQLTableJob",
                "description": "Job type identifier, must be 'ExtractMSSQLTableJob'",
            },
            "source": {
                "type": "object",
                "description": "Source MSSQL database configuration",
                "properties": {
                    "type": {
                        "type": "string",
                        "description": "Source type, typically 'db'",
                    },
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured source service",
                    },
                },
            },
            "destination": {
                "type": "object",
                "description": "Destination storage configuration for extracted data",
                "properties": {
                    "type": {
                        "type": "string",
                        "description": "Destination type, typically 'service'",
                    },
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured destination service",
                    },
                },
            },
            "params": {
                "type": "object",
                "properties": {
                    "input": {
                        "type": "object",
                        "description": "Source table extraction configuration",
                        "properties": {
                            "source_schema_name": {
                                "type": "string",
                                "description": "Source MSSQL schema name",
                            },
                            "source_table_name": {
                                "type": "string",
                                "description": "Source MSSQL table name",
                            },
                            "source_columns": {
                                "type": "array",
                                "minItems": 1,
                                "items": {"type": ["string"]},
                                "description": "List of column names to extract from source table",
                            },
                            "batch_size": {
                                "type": "integer",
                                "description": "Maximum number of rows to extract per batch",
                            },
                            "fetch_column": {
                                "type": "string",
                                "description": "Column name used for incremental extraction tracking (typically a timestamp or ID column)",
                            },
                            "fetch_column_type": {
                                "type": "string",
                                "enum": [
                                    "date",
                                    "smalldatetime",
                                    "datetime",
                                    "datetime2",
                                    "int",
                                    "tinyint",
                                    "smallint",
                                    "mediumint",
                                    "bigint",
                                ],
                                "description": "Data type of the fetch column",
                            },
                            "default_fetch_start": {
                                "type": ["string", "number"],
                                "description": "Starting value for fetch_column on initial extraction (timestamp or numeric value)",
                            },
                            "source_latency_interval_seconds": {
                                "type": ["integer", "null"],
                                "description": "Time buffer in seconds to account for source system latency, extracting data only up to this many seconds before current time",
                            },
                            "full_load": {
                                "type": "boolean",
                                "description": "Whether to perform a full table extraction instead of incremental, defaults to false",
                            },
                            "fetch_chunksize": {
                                "type": "integer",
                                "description": "Number of rows to fetch from database at a time, defaults to 100,000",
                            },
                            "lock_source_table": {
                                "type": "boolean",
                                "description": "Whether to acquire a table lock during extraction to ensure consistency, defaults to false",
                            },
                            "data_level": {
                                "type": "string",
                                "enum": ["level_3", "level_4"],
                                "description": "Data classification level for storage organization",
                            },
                        },
                        "required": [
                            "source_table_name",
                            "source_schema_name",
                            "batch_size",
                            "fetch_column",
                            "fetch_column_type",
                            "default_fetch_start",
                            "data_level",
                        ],
                    },
                    "output": {
                        "type": "object",
                        "description": "Output file format configuration",
                        "properties": {
                            "delimiter": {
                                "type": "string",
                                "description": "CSV field delimiter character (e.g., '\\t' for tab)",
                            },
                            "quotechar": {
                                "type": "string",
                                "description": "CSV quote character for escaping delimiters within fields",
                            },
                            "header": {
                                "type": "boolean",
                                "description": "Whether to include header row in output CSV",
                            },
                            "encoding": {
                                "type": "string",
                                "enum": ["utf8"],
                                "description": "Character encoding for output file",
                            },
                            "compression": {
                                "type": "string",
                                "enum": ["gzip"],
                                "description": "Compression format for output file",
                            },
                        },
                        "required": ["delimiter", "quotechar", "header", "encoding"],
                    },
                },
                "required": ["input", "output"],
            },
        },
        "required": ["job_type", "source", "destination", "params"],
    }

    """
    S3 path: <bucket>/baku/rdbms/<pipeline_name>/<job_name>/<data_level>/
                    <source_latency:%y_%m_%D>/<table_name>_<fetch_start>_<batch_id>.csv.gz
    Example job:
    --------------
    source:
      type: db
      service_name: test_mssql_source
    destination:
      type: service
      service_name: baku_s3
    params:
      input:
        source_schema_name: test26
        source_table_name: test_table
        source_columns:
          - ID
          - USER_ID
          - CREATED_ETL
          - UPDATED_ETL
        batch_size: 10000
        fetch_column: UPDATED_ETL
        fetch_column_type: datetime2
        default_fetch_start: 2010-01-01 00:00:00
        source_latency_interval_seconds: 60 # seconds
        data_level: "level_3"
        fetch_chunksize: 100000
        lock_source_table: true
        full_load: false
      output:
        delimiter: "\t"
        quotechar: '"'
        header: false
        encoding: utf8
        compression: gzip
"""

    def _parse_input(self):
        self.source_db = self.params["source"]["service_name"]
        self.baku_s3 = self.params["destination"]["service_name"]

        # input params
        self.input_params = self.params["params"]["input"]
        self.data_level = self.input_params["data_level"]

        # source info
        self.source_table_name = self.input_params["source_table_name"]
        self.source_schema_name = self.input_params["source_schema_name"]
        self.source_columns = self.input_params.get("source_columns", {})

        # fetch config
        self.batch_size = self.input_params["batch_size"]
        self.fetch_column = self.input_params["fetch_column"]
        self.fetch_column_type = self.input_params["fetch_column_type"]
        self.default_fetch_start = self.input_params["default_fetch_start"]
        self.source_latency_interval_seconds = self.input_params.get("source_latency_interval_seconds")
        self.lock_source_table = self.input_params.get("lock_source_table", False)
        self.fetch_chunksize = self.input_params.get("fetch_chunksize", self.DEFAULT_FETCH_CHUNKSIZE)
        self.full_load = self.input_params.get("full_load", False)
        self.output_config = self.params["params"]["output"]
        self.output_nullchar = self.output_config.pop("nullchar", "\\N")
        if not self.output_config.get("header") and not self.source_columns:
            raise exceptions.IllegalArgumentError(
                f"Either header or the source_columns must be defined. The provided header: "
                f"'{self.output_config.get('header')}' and source_columns: '{self.source_columns}' are empty"
            )

    @cached_property
    def destination_handler(self) -> StorageHandlerInterface:
        handler = self.secrets_handler.get_service(self.baku_s3, self.env_config, mode="write")
        assert isinstance(handler, StorageHandlerInterface)
        return handler

    @cached_property
    def source_handler(self) -> MSSQLHandler:
        handler = self.secrets_handler.get_service(self.source_db, self.env_config)
        handler.logger = self.logger
        assert isinstance(handler, MSSQLHandler)
        return handler

    @cached_property
    def catalog_handler(self) -> CatalogHandler:
        return CatalogHandler(
            self.env_config,
            self.metadata_handler,
            self.pipeline_name,
            self.pipeline_id,
            self.pipeline_lock_key,
            self.name,
            self.id,
        )

    def convert_to_mssql_compatible_str(self, value: dt.datetime | int | None) -> str:
        """
        Convert a value to mssql-compatible string.
        When we use the dt.datetimes directly in our queries, we may get conversion error, for instance:
        `select from abc where etl_updated > '2010-01-01 00:00:00.123000'`
        will raise an error if etl_updated is a DATETIME field,
        thus the value must be converted to DATETIME compatible precesion:
        `select from abc where etl_updated > '2010-01-01 00:00:00.123'`
        Parameters
        ----------
        value - the value that should be convered

        Returns - a string, representing the value, that is compatible with MSSQL
        -------

        """
        if value is None:
            return "NULL"
        match self.fetch_column_type.lower():
            case col_type if "int" in col_type:
                return str(value)
            case "date":
                return f"'{value.strftime('%Y-%m-%d')}'"
            case "smalldatetime":
                return f"'{value.strftime('%Y-%m-%d %H:%M:%S')}'"
            case "datetime":
                return f"'{value.strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]}'"
            case "datetime2":
                return f"'{value.strftime('%Y-%m-%d %H:%M:%S.%f')}'"

        raise ValueError(f"Failed to convert {value} to {self.fetch_column_type}")

    def _run(self):
        try:
            batch_id = str(uuid4())
            # fetch start is the ending point of the last iteration or the default
            if self.full_load:
                source_latency = None
                fetch_start = None
                fetch_end = None
                self.logger.info(
                    f"Running extraction with params: fetch_start: {fetch_start}, fetch_end: {fetch_end}, "
                    f"source_latency: {source_latency}, full_load: {self.full_load}"
                )
            else:
                source_latency = self._calculate_source_latency()
                fetch_start = self._get_fetch_start(self.catalog_handler)
                fetch_end = self._get_fetch_end(fetch_start, source_latency)

                # if fetch end is null then we didn't find any records to extract (can be caused by source_latency)
                if not fetch_end:
                    self.logger.info(f"No records found with value > {fetch_start} and < {source_latency}")
                    return

                if "int" in self.fetch_column_type.lower() and self.source_latency_interval_seconds is not None:
                    # In case with epoch, convert the int UNIX timestamp to datatime for more readable logging
                    # may not distinguish two cases when:
                    #   self.source_latency_interval_seconds is None and the fetch_column is int, incremental
                    #   vs
                    #   self.source_latency_interval_seconds is None and the fetch_column is int, in UNIX epoch
                    # in that case, the UNIX epoch types will be displayed as integers

                    fetch_start_dt = self._convert_unix_epoch_to_datetime(fetch_start)
                    fetch_end_dt = self._convert_unix_epoch_to_datetime(fetch_end)
                    source_latency_dt = self._convert_unix_epoch_to_datetime(source_latency)
                else:
                    fetch_start_dt = fetch_start
                    fetch_end_dt = fetch_end
                    source_latency_dt = source_latency

                self.logger.info(
                    f"Running extraction with params: fetch_start: {fetch_start_dt}, fetch_end: {fetch_end_dt}, "
                    f"source_latency: {source_latency_dt}, full_load: {self.full_load}"
                )

            if source_latency:
                formatted_latency = (
                    f"{source_latency:%Y_%m_%d}" if isinstance(source_latency, dt.datetime) else str(source_latency)
                )
            else:
                formatted_latency = dt.datetime.today().strftime("%Y_%m_%d")

            output_path = (
                f"s3://{self.destination_handler.bucket_name}/{self.destination_handler.default_prefix}/"
                f"rdbms/{self.pipeline_name}/{self.name}/"
                f"{self.data_level}/{formatted_latency}/"
            )

            try:
                query_start = time.time()
                data = self.get_data(fetch_end, fetch_start, full_load=self.full_load)
                first_item, data_reader = peek_iter(iter(data))
                columns = self.source_columns if self.source_columns else list(first_item.keys())
                columns += ["batch_id"]
                output_files, actual_fetch_start, actual_fetch_end = csv_writer(
                    storage_handler=self.destination_handler,
                    data_reader=data_reader,
                    columns=columns,
                    output_path=output_path,
                    batch_id=batch_id,
                    nullchar=self.output_nullchar,
                    fetch_column=self.fetch_column,
                    fetch_column_type=self.fetch_column_type,
                    **self.output_config,
                )
                duration = time.time() - query_start
                num_records = sum([file_metadata["count"] for file, file_metadata in output_files.items()])

                self._update_event_info(fetched_records=num_records, duration=round(duration, 4))
                self.logger.info(
                    f"""
                    Wrote {num_records} records in {len(output_files)} files.
                    fetch start: {actual_fetch_start} (in rows), {fetch_start} (in extract query),
                    fetch end: {actual_fetch_end} (in rows), {fetch_end} (in extract query).
                    Duration: {duration} seconds
                """
                )
            except Exception as err:
                self.logger.error(
                    f"Failed during the fetch from {self.source_db} and write process to S3", exc_info=True
                )
                raise exceptions.BakuError("Could not fetch and write the batch to S3", err) from err
        finally:
            self.source_handler.close()

        # Write catalog entries
        if output_files:
            try:
                source_metadata = {
                    "catalog_type": "RDBMS",
                    "schema_name": self.source_schema_name,
                    "table_name": self.source_table_name,
                    "fetch_start": str(fetch_start),
                    "fetch_end": str(fetch_end),
                    "fetch_type": self.fetch_column_type,
                    "num_records": num_records,
                    "metadata": {"db_type": "MSSQL", "full_load": self.full_load},
                    "source_latency": str(source_latency),
                }
                destination_metadata = [
                    {
                        "catalog_type": "S3",
                        "bucket": self.destination_handler.bucket_name,
                        "file_path": file,
                        "data_level": self.data_level,
                        "batch_id": batch_id,
                        "metadata": {
                            "num_records": file_metadata["count"],
                            "size": file_metadata["size"],
                        },
                    }
                    for file, file_metadata in output_files.items()
                ]

                self.catalog_handler.write_catalog_entry_partitioned_output(
                    source_metadata=source_metadata,
                    destination_type="S3",
                    destination_metadata=destination_metadata,
                    check_pipeline_lock=True,
                )
            except Exception as e:
                raise exceptions.BakuError("Could not write catalog entries", e) from e

            self._update_event_info(confirmed_records=num_records)

    def get_data(
        self, fetch_end: int | dt.datetime | None, fetch_start: int | dt.datetime | None, full_load: bool = False
    ) -> Generator[dict[str, Any]]:
        # if the self.source_columns are not defined we select all the available columns. by default we do not
        # specify the list of columns and select all the columns that are available in the source database
        # coz we want to have a robust solution and avoid the data loss
        fetch_start_str = self.convert_to_mssql_compatible_str(fetch_start)
        fetch_end_str = self.convert_to_mssql_compatible_str(fetch_end)
        wrapped_column_names = {f"[{str(col)}]" for col in self.source_columns}
        columns_to_select = ", ".join(wrapped_column_names) if self.source_columns else "*"
        lock_table_expr = " WITH (TABLOCK)" if self.lock_source_table else ""
        if full_load:
            conditions = ""
        else:
            if fetch_end is None or fetch_start is None:
                raise ValueError(
                    f"full_load is {full_load}, therefore both fetch_start and fetch_end must be specified, "
                    f'the values "{fetch_start}", "{fetch_end}" were provided instead'
                )
            conditions = f"""
                WHERE [{self.fetch_column}] > {fetch_start_str} AND [{self.fetch_column}] <= {fetch_end_str}
            """
        query = f"""
            SELECT {columns_to_select}
            FROM [{self.source_schema_name}].[{self.source_table_name}] {lock_table_expr}
            {conditions}
            ORDER BY [{self.fetch_column}] ASC
            """
        try:
            rows = self.source_handler.execute(query=query, chunksize=self.fetch_chunksize)
            for row in rows:
                # convert the pyodbc.Row to a python dictionary, where the keys are tne names of the columns
                # and the values are the corresponding values
                yield {row.cursor_description[i][0]: v for i, v in enumerate(row)}
        except Exception as err:
            raise exceptions.BakuError(f"Could not run query to fetch batch from source. Query: {query}") from err

    @staticmethod
    def _convert_unix_epoch_to_datetime(val: int) -> dt.datetime:
        if len(str(val)) == 13:  # 13 is the len of the epoch_ms
            return dt.datetime.fromtimestamp(val // 1000)
        return dt.datetime.fromtimestamp(val)

    def _get_fetch_start(self, catalog_handler: CatalogHandler) -> int | dt.datetime:
        # convert the native mssql type to basic PostgreSQL data types
        fetch_column_type = "bigint" if "int" in self.fetch_column_type.lower() else "timestamp"
        fetch_start_tuple = catalog_handler.read_last_fetch_end_value(
            schema_name=self.source_schema_name,
            table_name=self.source_table_name,
            fetch_type=fetch_column_type,
            default_value=self.default_fetch_start,
        )
        return fetch_start_tuple[0]

    def _get_fetch_end(
        self, fetch_start: int | dt.datetime, source_latency: dt.datetime | int | None
    ) -> int | dt.datetime:
        source_latency_str = self.convert_to_mssql_compatible_str(source_latency)
        fetch_start_str = self.convert_to_mssql_compatible_str(fetch_start)
        conditions = [f"[{self.fetch_column}] > {fetch_start_str}"]
        if source_latency:
            # case when the fetch_column_type is in UNIX Epoch
            if "int" in self.fetch_column_type.lower():
                conditions += [
                    f"""
                    (
                        (
                            LEN(CONVERT(VARCHAR(45), [{self.fetch_column}])) = 10
                            AND [{self.fetch_column}] < {source_latency_str}
                        )
                        OR
                        (
                            LEN(CONVERT(VARCHAR(45), [{self.fetch_column}])) = 13
                            AND [{self.fetch_column}] < CONVERT(BIGINT, {source_latency_str}) * 1000
                        )
                    )
                    """  # noqa: B950
                ]

            else:
                # case when the fetch_column_type is a datetime related type
                conditions += [f"[{self.fetch_column}] < {source_latency_str}"]
        query = f"""
                SELECT MAX([{self.fetch_column}]) AS fetch_end
                FROM (
                    SELECT TOP {self.batch_size} [{self.fetch_column}]
                    FROM [{self.source_schema_name}].[{self.source_table_name}]
                    WHERE {' AND '.join([c for c in conditions if c])}
                    ORDER BY [{self.fetch_column}] ASC
                ) batch;
        """
        try:
            execution_started = time.time()
            result = self.source_handler.execute(query)
            fetch_end = list(result)[0].fetch_end

            # A fix for the edge case with datetime2 fetch_end.
            # Pyodbc cuts the real fetch_end value "2023-11-08 10:01:31.753 000 01" to "2023-11-08 10:01:31.753 000"
            # That causes an empty list returned by the fetch data query.
            # Here we artificially add one microsecond to the datetime2 fetch_end which ensures
            # that we will catch the last updates.
            self.logger.info(f"CURRENT: {str(fetch_start)=}, {str(fetch_end)=}")
            if fetch_end and self.fetch_column_type.lower() == "datetime2":
                fetch_end = fetch_end + dt.timedelta(microseconds=1)
                if source_latency:
                    fetch_end = min(fetch_end, source_latency)
                self.logger.info(f"NEW: {str(fetch_start)=}, {str(fetch_end)=}")

            duration = time.time() - execution_started
            self._update_event_info(fetch_end_query_seconds=round(duration, 4))
        except Exception as e:
            self.source_handler.close()
            raise exceptions.BakuError(f"Could not get fetch_end value from source DB. Failed query: {query}", e) from e
        return fetch_end

    def _calculate_source_latency(self) -> dt.datetime | int | None:
        # return None only in case of integer fetch column
        if not self.source_latency_interval_seconds and "int" in self.fetch_column_type.lower():
            return

        # always calculate the source latency column for timestamp fetch_column and integer epochs
        # when it is not provided, set it to zero to avoid gaps in the extraction, since
        # undefined source_latency may lead to the extractions in the future -> missing extracts on the following runs
        latency_in_seconds = self.source_latency_interval_seconds if self.source_latency_interval_seconds else 0
        query_latency_expr = f"DATEADD(SECOND, -{latency_in_seconds},  CURRENT_TIMESTAMP)"
        try:
            if "int" in self.fetch_column_type.lower():
                # in this case we expect to get latency as unix epoch in integer
                query = f"SELECT CONVERT({self.fetch_column_type}, DATEDIFF(SECOND, '1970-01-01', (SELECT {query_latency_expr}))) as latency"  # noqa: B950
            else:
                query = f"SELECT CONVERT({self.fetch_column_type}, {query_latency_expr}) as latency"
            result = self.source_handler.execute(query)
            source_latency: dt.datetime | int = list(result)[0].latency
        except Exception as e:
            raise exceptions.BakuError("Could not get source_latency from source database", e) from e
        return source_latency


def csv_writer(
    storage_handler: StorageHandlerInterface,
    data_reader: Generator | Iterator,
    columns: list[str],
    output_path: str,
    batch_id: str,
    fetch_column: str,
    fetch_column_type: str,
    compression: bool = True,
    buffer_size: int = 200000000,
    partition_time_limit: int = 5,
    partition_size_limit: int = 50000000,
    partition_count_limit: int = 200000,
    partition_keys: list[str] | None = None,
    nullchar: str = "",
    **output_config,
) -> tuple[dict[str, dict[str, Any]], int | dt.datetime, int | dt.datetime]:
    if "int" in fetch_column_type.lower():
        actual_fetch_start = 2**128  # higher than the max value of bigint in MSSQL & PostgreSQL
        actual_fetch_end = 0
    else:
        actual_fetch_start = datetime.max
        actual_fetch_end = datetime.min

    partition_keys = [] if partition_keys is None else partition_keys
    partitioned_buffer = PartitionedBuffer(
        size_limit=buffer_size,
        partition_time_limit=dt.timedelta(minutes=partition_time_limit),
        partition_size_limit=partition_size_limit,
        partition_count_limit=partition_count_limit,
        auto_flush=True,
    )

    for record in data_reader:
        partitions = [record[key] for key in partition_keys]
        partition_key = "|".join(partitions)

        if not partitioned_buffer.has_key(partition_key):  # noqa: W601
            partitioned_buffer.setup_partition(
                partition_key,
                on_flush=partial(
                    _write_csv_file,
                    output_path=output_path,
                    columns=columns,
                    compression=compression,
                    batch_id=batch_id,
                    storage=storage_handler,
                    partitions=partitions,
                    nullchar=nullchar,
                    **output_config,
                ),
            )

        actual_fetch_start = min(record[fetch_column], actual_fetch_start)
        actual_fetch_end = max(record[fetch_column], actual_fetch_end)
        partitioned_buffer.add(partition_key, record)

    partitioned_buffer.flush(force=True)

    results = {}
    for _partition_key, files in partitioned_buffer.results.items():
        for metrics in files:
            file = metrics.pop("file")
            results[file] = metrics

    return results, actual_fetch_start, actual_fetch_end


def _write_csv_file(
    content: list[dict],
    storage: StorageHandlerInterface,
    output_path: str,
    columns: list[str],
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
        writer = csv.DictWriter(csvfile, fieldnames=columns, **output_config)
        dialect = writer.writer.dialect

        if header:
            writer.writeheader()
            # extend the record with batch_id
            total_size += len(dialect.delimiter.join(columns).encode("utf-8") + dialect.lineterminator.encode("utf-8"))

        for record in content:
            # extend the record with batch_id
            record["batch_id"] = batch_id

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
                dialect.delimiter.join([str(v) for v in record.values()]).encode("utf-8")
                + dialect.lineterminator.encode("utf-8")
            )

    return {"file": output_path, "count": num_records, "size": total_size}

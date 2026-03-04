# Python Standard Library
import json
import re
from datetime import datetime
from time import time
from uuid import uuid4

# Third Party Dependencies
import psycopg2.extras

# Baku Dependencies
from baku import exceptions
from baku.handlers.catalog import CatalogHandler
from baku.jobs import JobInterface

from .readers import read
from .writers import csv_writer


class ExtractPostgreSQLTableJob(JobInterface):
    type = "extract-postgresql-table-job"
    schema = {
        "$id": "extract-postgresql-table-job",
        "properties": {
            "job_type": {
                "const": "ExtractPostgreSQLTableJob",
                "description": "Job type identifier, must be 'ExtractPostgreSQLTableJob'",
            },
            "depends_on": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of job names that must complete successfully before this job runs",
            },
            "source": {
                "type": "object",
                "description": "Source PostgreSQL database configuration",
                "properties": {
                    "type": {
                        "const": "db",
                        "description": "Source type, must be 'db'",
                    },
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured source service",
                    },
                },
                "required": ["service_name"],
            },
            "destination": {
                "type": "object",
                "description": "Destination storage configuration for extracted data",
                "properties": {
                    "type": {
                        "const": "service",
                        "description": "Destination type, must be 'service'",
                    },
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured destination service",
                    },
                },
                "required": ["service_name"],
            },
            "params": {
                "type": "object",
                "properties": {
                    "input": {
                        "type": "object",
                        "description": "Source table extraction configuration",
                        "properties": {
                            "data_level": {
                                "type": "string",
                                "enum": ["level_3", "level_4"],
                                "description": "Data classification level for storage organization",
                            },
                            "source_schema_name": {
                                "type": "string",
                                "description": "Source PostgreSQL schema name",
                            },
                            "source_table_name": {
                                "type": "string",
                                "description": "Source PostgreSQL table name",
                            },
                            "source_columns": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "List of column names to extract from source table",
                            },
                            "source_where_conditions": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Optional WHERE clause conditions to filter extracted rows",
                            },
                            "nested_limit": {
                                "type": "number",
                                "description": "Limit for nested query iterations, defaults to 1",
                            },
                            "batch_size": {
                                "type": "number",
                                "description": "Maximum number of rows to extract per batch",
                            },
                            "fetch_column": {
                                "type": "string",
                                "description": "Column name used for incremental extraction tracking (typically a timestamp or ID column)",
                            },
                            # restrict the types so we know the job correctly handles the type
                            "fetch_column_type": {
                                "type": "string",
                                "enum": ["timestamptz", "timestamp", "bigint", "int", "integer"],
                                "description": "Data type of the fetch column",
                            },
                            "source_latency_interval_seconds": {
                                "type": "number",
                                "description": "Time buffer in seconds to account for source system latency, extracting data only up to this many seconds before current time",
                            },
                            "default_fetch_start": {
                                "type": ["string", "number"],
                                "description": "Starting value for fetch_column on initial extraction (timestamp or numeric value)",
                            },
                            "terminate_long_running_transactions": {
                                "type": "boolean",
                                "description": "Whether to terminate long-running transactions before extraction to prevent blocking",
                            },
                            "cancel_excluded_users": {
                                "type": "array",
                                "items": {"type": ["string", "null"]},
                                "description": "List of database users whose transactions should not be terminated, defaults to empty list",
                            },
                        },
                        "required": [
                            "data_level",
                            "source_schema_name",
                            "source_table_name",
                            "source_columns",
                            "batch_size",
                            "fetch_column",
                            "fetch_column_type",
                            "default_fetch_start",
                            "terminate_long_running_transactions",
                        ],
                        "additionalProperties": False,
                    },
                    "output": {
                        "type": "object",
                        "description": "Output file format configuration",
                        "properties": {
                            "format": {
                                "type": "string",
                                "enum": ["csv"],
                                "description": "Output file format, currently only 'csv' is supported",
                            },
                            "delimiter": {
                                "type": "string",
                                "description": "CSV field delimiter character (e.g., '\\t' for tab)",
                            },
                            "quotechar": {
                                "type": "string",
                                "description": "CSV quote character for escaping delimiters within fields",
                            },
                            "quoting": {
                                "type": "number",
                                "enum": [0, 1, 2],
                                "description": "CSV quoting mode: 0=MINIMAL, 1=ALL, 2=NON_NUMERIC",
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
                            "nullchar": {
                                "type": "string",
                                "description": "Character sequence representing NULL values in the CSV, defaults to '\\N'",
                            },
                            "partition_keys": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Column names to use for partitioning output files into subdirectories",
                            },
                        },
                        "required": [
                            "format",
                            "delimiter",
                            "quotechar",
                            "quoting",
                            "header",
                            "encoding",
                        ],
                        "additionalProperties": False,
                    },
                },
                "required": ["input", "output"],
            },
        },
        "required": ["job_type", "depends_on", "source", "destination", "params"],
    }

    """
    S3 path: <bucket>/baku/rdbms/<pipeline_name>/<job_name>/<data_level>/
                    <source_latency:%Y_%m_%d>/<partition_keys>/{batch_id}_{timestamp}.csv.gz
    """

    def _parse_input(self):
        # Pre-assign source connection and cursor
        self.source_connection = None
        self.source_cursor = None

        self.source_db = self.params["source"]["service_name"]
        self.destination_name = self.params["destination"]["service_name"]
        self.input_params = self.params["params"]["input"]
        self.data_level = self.input_params["data_level"]
        self.nested_limit = self.input_params.get("nested_limit", 1)
        self.source_table_name = self.input_params["source_table_name"]
        self.source_schema_name = self.input_params["source_schema_name"]
        self.source_columns = self.input_params["source_columns"]
        self.batch_size = self.input_params["batch_size"]
        self.fetch_column = self.input_params["fetch_column"]
        self.default_fetch_start = self.input_params["default_fetch_start"]
        self.source_latency_interval_seconds = self.input_params.get("source_latency_interval_seconds", 0)
        self.cancel_excluded_users = self.input_params.get("cancel_excluded_users", [])
        self.output_config = self.params["params"]["output"]
        self.output_config.pop("format", None)  # Only csv so far.
        self.output_nullchar = self.output_config.pop("nullchar", "\\N")

        # TODO: Create a list of allowed fetch_column_type and conditions and check input against it.
        self.fetch_column_type = self.input_params["fetch_column_type"]
        self.source_where_conditions = self.input_params.get("source_where_conditions", [])

        # Check if compression is valid.
        self.output_compression = self.output_config.get("compression")
        if self.output_compression and not self.output_compression == "gzip":
            raise exceptions.InvalidArgumentError(f"Unknown compression {self.output_compression}")

        # Check parameters of transaction cancellation since this can impact services
        if not isinstance(self.source_latency_interval_seconds, int):
            raise exceptions.InvalidArgumentError(
                f"Parameter 'latency_interval_seconds' accepts only int type. Got: {self.source_latency_interval_seconds}"
            )

        # https://github.com/n26/rds-provisioning/blob/540dafefb6cc3f3a105fad2104bc4260cc891d5e/sql/V007__Create_utility_functions.sql#L236 # noqa B950
        # currently installed version https://github.com/n26/data-engineering-tools/blob/master/automation/limit-transaction-lifetime/pg-install-lrt.sql # noqa B950
        self.terminate_long_running_transactions = self.input_params.get("terminate_long_running_transactions", False)
        if not isinstance(self.terminate_long_running_transactions, bool):
            raise exceptions.InvalidArgumentError(
                f'Parameter "terminate_long_running_transactions" accepts only '
                f"boolean type. Got: {self.terminate_long_running_transactions}"
            )
        else:
            if self.terminate_long_running_transactions and not self.source_latency_interval_seconds:
                raise exceptions.InvalidArgumentError(
                    '"source_latency_interval_seconds" must be an integer greater than 0'
                    ' if "terminate_long_running_transactions" is enabled.'
                )

    def _run(self):
        catalog_handler = self._get_catalog_handler()
        source_db_handler = self._get_source_handler()
        destination_s3_handler = self._get_destination_handler()
        batch_id = str(uuid4())

        try:
            self.source_connection = source_db_handler.connect()
            # note: it is not possible to call execute against server side cursor multiple times
            self.source_cursor = self.source_connection.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        except Exception as err:
            raise exceptions.BakuError("Could not get connection to source database", err) from err

        # step 1 calculate the minimum latency allowed (i.e., not newer data than 10 minutes go)
        source_latency = self._calculate_source_latency()
        self.logger.debug(f"Source latency calculated: {source_latency}")

        if self.terminate_long_running_transactions:
            self._terminate_long_running_transactions()

        fetch_start = self._get_fetch_start(catalog_handler)
        fetch_end = self._get_fetch_end(fetch_start, source_latency)

        # If fetch_end is null then we didn't find any records to extract (can be caused by latency_interval_seconds).
        # Finishes the job.
        if not fetch_end:
            self.logger.info(
                f"""
                No records found for {self.source_schema_name}.{self.source_table_name} with newer
                fetch value: {fetch_start}, source_latency: {source_latency}
            """
            )

            return

        # TODO: assumptions are based on fetch column being a timestamp
        # we could fix this for integer based inputs by checking there are no rows
        # with ids in range but with latency col > source_latency_seconds
        # if there are indexes it should not be expensive
        conditions = [
            f"{self.fetch_column} > '{fetch_start}'::{self.fetch_column_type}",
            f"{self.fetch_column} <= '{fetch_end}'::{self.fetch_column_type}",
            *self.source_where_conditions,
        ]

        batch_query = (
            f" SELECT {', '.join(self.source_columns)}"
            f" FROM {self.source_schema_name}.{self.source_table_name}"
            f" WHERE {' AND '.join([c for c in conditions if c])}"
            f" ORDER BY {self.fetch_column} ASC;"
        )

        db_reader = read(
            query=batch_query,
            src_cursor=self.source_cursor,
            batch_id=batch_id,
            nested_limit=self.nested_limit,
        )

        formatted_latency = (
            f"{source_latency:%Y_%m_%d}" if isinstance(source_latency, datetime) else str(source_latency)
        )
        output_path = (
            f"s3://{destination_s3_handler.bucket_name}/{destination_s3_handler.default_prefix}/"
            f"rdbms/{self.pipeline_name}/{self.name}/"
            f"{self.data_level}/{formatted_latency}/"
        )

        try:
            query_start = time()
            source_is_provisioned_audit_log = (
                f"{self.source_schema_name}.{self.source_table_name}" == "auditing.audit_log_dml"
            )
            dest_columns = [re.split(" as ", c, flags=re.IGNORECASE)[-1] for c in self.source_columns]
            dest_columns += ["batch_id"]  # batch_id is appended by the reader.

            output_files, fetch_end_audit_log_migration = csv_writer(
                storage_handler=destination_s3_handler,
                data_reader=db_reader,
                output_path=output_path,
                columns=dest_columns,
                fetch_column=self.fetch_column,
                fetch_column_type=self.fetch_column_type,
                batch_id=batch_id,
                nullchar=self.output_nullchar,
                source_is_provisioned_audit_log=source_is_provisioned_audit_log,
                **self.output_config,
            )
            duration = time() - query_start
            num_records = sum([file_metadata["count"] for file, file_metadata in output_files.items()])
            actual_fetch_end = max([file_metadata["actual_fetch_end"] for file, file_metadata in output_files.items()])

            self._update_event_info(fetched_records=num_records, batch_query_seconds=round(duration, 4))
            self.logger.info(
                f"""
                Wrote {num_records} records in {len(output_files)} files.
                Actual fetch end value: {actual_fetch_end}.
                Duration: {duration} seconds
            """
            )
        except Exception as err:
            raise exceptions.BakuError(f"Could not run query to fetch batch from source. Query: {batch_query}") from err
        finally:
            self.source_cursor.close()
            self.source_connection.close()

        # Write catalog entries
        try:
            source_metadata = {
                "catalog_type": "RDBMS",
                "schema_name": self.source_schema_name,
                "table_name": self.source_table_name,
                "fetch_start": str(fetch_start),
                "fetch_end": str(actual_fetch_end),
                "fetch_type": self.fetch_column_type,
                # format such as [{"partition": "2021-11-09", "event_id": 3622528028}]
                "fetch_end_audit_log_migration": json.dumps(fetch_end_audit_log_migration, default=str),
                "num_records": num_records,
                "metadata": {"db_type": "PostgreSQL"},
                "source_latency": str(source_latency),
            }
            destination_metadata = [
                {
                    "catalog_type": "S3",
                    "bucket": destination_s3_handler.bucket_name,
                    "file_path": file,
                    "data_level": self.data_level,
                    "batch_id": batch_id,
                    "metadata": {
                        "num_records": file_metadata["count"],
                        "size": file_metadata["size"],
                        "fetch_start": str(fetch_start),
                        "fetch_end": str(fetch_end),
                    },
                }
                for file, file_metadata in output_files.items()
            ]

            catalog_handler.write_catalog_entry_partitioned_output(
                source_metadata=source_metadata,
                destination_type="S3",
                destination_metadata=destination_metadata,
                check_pipeline_lock=True,
            )
        except Exception as err:
            raise exceptions.BakuError("Could not write catalog entries", err) from err

        self._update_event_info(confirmed_records=num_records)

    def _get_catalog_handler(self):
        return CatalogHandler(
            self.env_config,
            self.metadata_handler,
            self.pipeline_name,
            self.pipeline_id,
            self.pipeline_lock_key,
            self.name,
            self.id,
        )

    def _get_source_handler(self):
        return self.secrets_handler.get_service(self.source_db, self.env_config)

    def _get_destination_handler(self):
        return self.secrets_handler.get_service(self.destination_name, self.env_config)

    def _get_fetch_start(self, catalog_handler: CatalogHandler):
        """Returns the ending point of the last iteration or the default"""
        try:
            return catalog_handler.read_last_fetch_end_value(
                schema_name=self.source_schema_name,
                table_name=self.source_table_name,
                fetch_type=self.fetch_column_type,
                default_value=self.default_fetch_start,
            )[0]
        except Exception as err:
            raise exceptions.BakuError("Could not get fetch start from catalog") from err

    def _get_fetch_end(self, fetch_start, source_latency):
        try:
            conditions = [
                f"{self.fetch_column} > '{fetch_start}'::{self.fetch_column_type}",
                *self.source_where_conditions,
            ]

            # If the latency is an integer(epoch) it should consider if the column has precision of seconds or milliseconds.
            # If not, just use it as a timestamp.
            if source_latency:
                if self.fetch_column_type.lower() in ("int", "bigint", "integer"):
                    conditions += [
                        f"""
                        (
                            (LENGTH({self.fetch_column}::varchar) = 10
                                AND {self.fetch_column} < '{source_latency}'::{self.fetch_column_type})
                            OR
                            (LENGTH({self.fetch_column}::varchar) = 13
                                AND {self.fetch_column} < '{source_latency}'::{self.fetch_column_type} * 1000)
                        )
                    """
                    ]
                else:
                    conditions += [f"{self.fetch_column} < '{source_latency}'::{self.fetch_column_type}"]

            fetch_end_query = (
                f" SELECT MAX({self.fetch_column}) AS fetch_end"
                f" FROM ("
                f"     SELECT {self.fetch_column}"
                f"     FROM {self.source_schema_name}.{self.source_table_name} "
                f"     WHERE {' AND '.join([c for c in conditions if c])}"
                f"     ORDER BY {self.fetch_column} ASC"
                f"     LIMIT {self.batch_size}"
                f" ) batch;"
            )

            fetch_end_started = time()
            self.source_cursor.execute(fetch_end_query)
            result = self.source_cursor.fetchone()
            duration = time() - fetch_end_started
            self._update_event_info(fetch_end_query_seconds=round(duration, 4))
            return result["fetch_end"]
        except Exception as err:
            self.source_cursor.close()
            self.source_connection.close()
            raise exceptions.BakuError("Could not get fetch_end value from source DB", err) from err

    def _terminate_long_running_transactions(self):
        # TRY to cancel long running transactions
        # if we cannot cancel them due to a migration or similar running then abort
        # https://github.com/n26/data-engineering-tools/blob/master/automation/limit-transaction-lifetime/pg-install-lrt.sql
        self.logger.debug("Preparing to run long session termination function")
        self.source_cursor.execute("SELECT rolname FROM pg_roles WHERE rolname ILIKE '%amldumper%'")
        amldumper_users = [r["rolname"] for r in self.source_cursor.fetchall()]
        user_exclusion_list = ", ".join(self.cancel_excluded_users + amldumper_users)
        self.logger.info(f"Users to be excluded from LRT cancellation: '{user_exclusion_list}'")
        # need to check if it's a single tuple and function
        cancel_tx_query = (
            f"SELECT result, version, message "
            f"FROM prov_external.terminate_long_running_sessions({self.source_latency_interval_seconds}, '{user_exclusion_list}');"
        )
        self.source_cursor.execute(cancel_tx_query)
        terminate_result = self.source_cursor.fetchone()
        # add query termination result to Baku DB (no query details should be logged)
        self._update_event_info(
            query_termination_result=terminate_result["result"],
            query_termination_function_version=terminate_result["version"],
        )
        # integration tests could return empty message (query termination is not fully supported)
        if terminate_result["message"]:
            try:
                # expected query output: list of jsons as text
                parsed_output = json.loads(terminate_result["message"])
                output_list: list[dict] = []
                for item in parsed_output:
                    output_list.append(
                        {
                            "user": item.get("user"),
                            "xact_start": item.get("xact_start"),
                            "query_start": item.get("query_start"),
                        }
                    )
                self._update_event_info(query_termination_details=output_list)
            except json.decoder.JSONDecodeError as e:
                self.logger.error(f"Termination function parse error returned: {e}")

        if terminate_result["result"] == 1:
            self.logger.info(
                f"Termination function successfully ran and returned: {terminate_result['result']}, {terminate_result['version']}"
            )
        else:
            self.source_cursor.close()
            self.source_connection.close()
            raise exceptions.ResourceQueryError(
                f"Query termination on {self.source_db} failed with message: {terminate_result['message']}"
            )

    def _calculate_source_latency(self):
        if not self.source_latency_interval_seconds:
            return 0

        try:
            if self.fetch_column_type.lower() in ("int", "bigint", "integer"):
                query = (
                    f"SELECT extract('epoch' "
                    f"FROM ("
                    f"  CURRENT_TIMESTAMP - "
                    f"  INTERVAL '{self.source_latency_interval_seconds} SECONDS'"
                    f")"
                    f")::{self.fetch_column_type} AS source_latency;"
                )
            else:
                query = (
                    f"SELECT CURRENT_TIMESTAMP - INTERVAL '{self.source_latency_interval_seconds} SECONDS' "
                    f"AS source_latency;"
                )

            self.source_cursor.execute(query)
            result = self.source_cursor.fetchone()

            self.logger.debug(f"Look back calculated: {result['source_latency']}")
            return result["source_latency"]
        except Exception as err:
            self.source_cursor.close()
            self.source_connection.close()
            raise exceptions.BakuError("Could not get look back from source database", err) from err

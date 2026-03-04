"""
This job is designed to specifically extract N26 provisioned PostgreSQL audit logs from `auditing.audit_log_dml`

"""

# Python Standard Library
import json
import re
from collections.abc import Generator
from datetime import date, datetime
from time import time
from uuid import uuid4

# Third Party Dependencies
import psycopg2.extras

# Baku Dependencies
from baku import exceptions
from baku.handlers.catalog import CatalogHandler
from baku.jobs import JobInterface

from .writers import csv_writer_audit_log_extract as csv_writer


class ExtractPostgreSQLAuditLogJob(JobInterface):
    DEFAULT_PARTITION_LIMIT = 3
    type = "extract-postgresql-audit-log-job"
    schema = {
        "$id": "extract-postgresql-audit-log-job",
        "properties": {
            "job_type": {
                "const": "ExtractPostgreSQLAuditLogJob",
                "description": "Job type identifier, must be 'ExtractPostgreSQLAuditLogJob'",
            },
            "depends_on": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of job names that must complete successfully before this job runs",
            },
            "source": {
                "type": "object",
                "description": "Source PostgreSQL database configuration with audit logging",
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
                "description": "Destination storage configuration for extracted audit logs",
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
            "job_migration_flag": {
                "type": "boolean",
                "description": "Flag to enable reading additional columns for migration from ExtractPostgreSQLTableJob",
            },
            "params": {
                "type": "object",
                "properties": {
                    "input": {
                        "type": "object",
                        "description": "Audit log extraction configuration",
                        "properties": {
                            "data_level": {
                                "type": "string",
                                "enum": ["level_3", "level_4"],
                                "description": "Data classification level for storage organization",
                            },
                            "source_schema_name": {
                                "type": "string",
                                "description": "Source PostgreSQL audit log schema name (typically 'auditing')",
                            },
                            "source_table_name": {
                                "type": "string",
                                "description": "Source PostgreSQL audit log table name (typically 'audit_log_dml')",
                            },
                            "source_columns": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "List of column names to extract from audit log table",
                            },
                            "partition_limit": {
                                "type": "number",
                                "minimum": 2,
                                "description": "Maximum number of date partitions to process in a single run, defaults to 3",
                            },
                            "source_where_conditions": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Optional WHERE clause conditions to filter audit log entries",
                            },
                            "nested_limit": {
                                "type": "number",
                                "description": "Limit for nested query iterations, defaults to 1",
                            },
                            "batch_size": {
                                "type": "number",
                                "description": "Maximum number of rows to extract per batch",
                            },
                            "audit_log_target_tables": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "List of target table names to extract audit logs for",
                            },
                            "audit_log_target_schemas": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Optional list of target schema names to filter audit logs",
                            },
                            "source_latency_interval_seconds": {
                                "type": "number",
                                "description": "Time buffer in seconds to account for source system latency, extracting data only up to this many seconds before current time",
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
                            "source_latency_interval_seconds",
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
        # flag to try reading additional column to migrate from ExtractPostgreSQLTableJobs
        self.job_migration_flag = self.params.get("job_migration_flag", False)
        self.destination_name = self.params["destination"]["service_name"]
        self.input_params = self.params["params"]["input"]
        self.data_level = self.input_params["data_level"]
        self.nested_limit = self.input_params.get("nested_limit", 1)
        self.source_table_name = self.input_params["source_table_name"]
        self.source_schema_name = self.input_params["source_schema_name"]
        self.source_columns = self.input_params["source_columns"]
        self.batch_size = int(self.input_params["batch_size"])
        # audit_log_target_tables is a list of table names to look up in the auditing.audit_log_ddl table
        self.audit_log_target_tables = self.input_params.get("audit_log_target_tables", [])
        self.audit_log_target_schemas = self.input_params.get("audit_log_target_schemas", ["public"])
        self.source_latency_interval_seconds = self.input_params["source_latency_interval_seconds"]
        # minimum value is 2; otherwise partition_start_date will be limited by 1 and it won't proceed any further
        self.partition_limit = self.input_params.get("partition_limit", self.DEFAULT_PARTITION_LIMIT)
        self.cancel_excluded_users = self.input_params.get("cancel_excluded_users", [])
        self.output_config = self.params["params"]["output"]
        self.output_config.pop("format", None)  # Only csv so far.
        self.output_nullchar = self.output_config.pop("nullchar", "\\N")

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
        else:
            # for now do not allow less than 10 minutes
            if self.source_latency_interval_seconds < 600:
                raise exceptions.InvalidArgumentError(
                    f"Parameter 'latency_interval_seconds' must be greater than 600 seconds. "
                    f"Got: {self.source_latency_interval_seconds}"
                )

        # https://github.com/n26/rds-provisioning/blob/540dafefb6cc3f3a105fad2104bc4260cc891d5e/sql/V007__Create_utility_functions.sql#L236
        # currently installed version
        # https://github.com/n26/data-engineering-tools/blob/master/automation/limit-transaction-lifetime/pg-install-lrt.sql
        self.terminate_long_running_transactions = self.input_params.get("terminate_long_running_transactions", False)
        if not isinstance(self.terminate_long_running_transactions, bool):
            raise exceptions.InvalidArgumentError(
                f'Parameter "terminate_long_running_transactions" accepts only boolean type. '
                f"Got: {self.terminate_long_running_transactions}"
            )

        # initialise rows_processed
        self.rows_extracted = 0
        self.EVENT_ID_START = 0
        """
        SOURCE_LATENCY_ADDITIONAL_BUFFER adds a fixed source latency amount of 60 units (seconds)
            this handles autocommit usage and potential delays between various query's execution
        For example,
          if you kill transactions that are older than 10 minutes and you query the data that is up to 10 minutes old
          but the request to read the data comes in 30 seconds later than the request to kill the transactions,
          then within these 30 seconds there can still be transactions that are long-running
          plus row visibility can change between new transactions
        """
        self.SOURCE_LATENCY_ADDITIONAL_BUFFER = 300
        self.SOURCE_LATENCY_COLUMN = "rev_timestamp"
        self.SOURCE_LATENCY_COLUMN_TYPE = "timestamptz"
        return self.params["params"]

    def _run(self):  # noqa [C901]
        catalog_handler = self._get_catalog_handler()
        source_db_handler = self._get_source_handler()
        destination_s3_handler = self._get_destination_handler()
        batch_id = str(uuid4())

        try:
            self.source_connection = source_db_handler.connect()
            self.source_connection.autocommit = True
            # note: it is not possible to call execute against server side cursor multiple times
            self.source_cursor = self.source_connection.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            # since we do not use the regular handler methods we need to set the STATEMENT TIMEOUT manually
            self.source_cursor.execute(f"SET statement_timeout = {source_db_handler.STATEMENT_TIMEOUT};")
        except Exception as err:
            raise exceptions.BakuError("Could not get connection to source database", err) from err

        source_latency = self._calculate_source_latency()
        self.logger.debug(f"Source latency calculated: {source_latency}")

        if self.terminate_long_running_transactions:
            self._terminate_long_running_transactions()

        self.source_cursor.execute("SELECT NOW()::timestamp::date::text AS today;")
        today = self.source_cursor.fetchone()["today"]

        # migration logic for ExtractPostgreSQLTableJob -> ExtractPostgreSQLAuditLogJob
        fetch_end_column = "fetch_end"
        if self.job_migration_flag:
            # flag is to avoid running the query every job run
            # the catalog query here is potentially expensive due to
            # job_id lookups on the table `baku_metadata.job_event_log`
            last_job_type = self.check_last_rdbms_catalog_job_type(catalog_handler=catalog_handler)
            if last_job_type == "extract-postgresql-table-job":
                fetch_end_column = "fetch_end_audit_log_migration"

        fetch_start = self.fetch_catalog_state(catalog_handler=catalog_handler, fetch_end_column=fetch_end_column)
        self.logger.info(f"Found fetch start value: {fetch_start}")
        if not fetch_start:
            partition_date = self.fetch_auditing_start_point()
            # save state if we don't find any results. It means the table doesn't exist
            if not partition_date:
                # if partition_date is not found persist today's partition and "event_id": 0 to rdbms_state
                catalog_handler.update_rdbms_state(
                    fetch_end=json.dumps([{"partition": str(today), "event_id": self.EVENT_ID_START}], default=str)
                )
                self.logger.info(
                    f"""No records found for {self.source_schema_name}.{self.source_table_name}.
                        Saved partition date: {str(today)}"""
                )
                return

            # the result being in a list is just to put this in the same data structure as returned by the catalog
            fetch_start = [{"partition": str(partition_date), "event_id": self.EVENT_ID_START}]
            self.logger.info(f"Set fetch start value to: {fetch_start}")

        db_reader = self.db_reader_chunked_audit_table(
            fetch_start=fetch_start[0],
            catalog_handler=catalog_handler,
            source_latency=source_latency,
            batch_id=batch_id,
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
            dest_columns = [re.split(" as ", c, flags=re.IGNORECASE)[-1] for c in self.source_columns]
            dest_columns += ["batch_id"]  # batch_id is appended by the reader.
            # use the writer to track the actual fetch end values
            output_files, fetch_end = csv_writer(
                storage_handler=destination_s3_handler,
                data_reader=db_reader,
                output_path=output_path,
                columns=dest_columns,
                batch_id=batch_id,
                nullchar=self.output_nullchar,
                **self.output_config,
            )
            duration = time() - query_start
            num_records = sum([file_metadata["count"] for file, file_metadata in output_files.items()])

            self._update_event_info(fetched_records=num_records, batch_query_seconds=round(duration, 4))
            self.logger.info(
                f"""
                Wrote {num_records} records in {len(output_files)} files.
                Fetch start: {json.dumps(fetch_start, default=str)}
                Fetch end: {json.dumps(fetch_end, default=str) if fetch_end else 'N/A'}.
                Duration: {duration} seconds
            """
            )
        except Exception as err:
            raise exceptions.BakuError(f"Could not run query to fetch batch from source. {err}") from err
        finally:
            self.source_cursor.close()
            self.source_connection.close()

        if not fetch_end or not output_files:
            # intermediate empty search results are saved before this point so we can safely exit
            self.logger.info(f"Job exiting early. No newer data found after: {str(fetch_start)}")
            return self.params["params"]
        # Write catalog entries
        try:
            # rdbms catalog takes the job's fetch_start/fetch_end for writing the single catalog entry
            source_metadata = {
                "catalog_type": "RDBMS",
                "schema_name": self.source_schema_name,
                "table_name": self.source_table_name,
                "fetch_start": json.dumps(fetch_start, default=str),
                "fetch_end": json.dumps(fetch_end, default=str),
                "fetch_type": "partition_date, event_id",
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
                        # rev_timestamp bounds for metabase dashboards is collected in the csv writer
                        "fetch_start": str(file_metadata["fetch_start"]),
                        "fetch_end": str(file_metadata["fetch_end"]),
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

        return self.params["params"]

    def _parse_output(self, input):
        return self.params["params"]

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

    def check_last_rdbms_catalog_job_type(self, catalog_handler):
        """We need to know if the last job was from ExtractPostgreSQLTableJob
        if it is we should fetch state from fetch_end_audit_log_migration"""

        result = catalog_handler.read_last_rdbms_catalog_entry_job_type()
        if result:
            last_job_type = result[0]
            return last_job_type

    def fetch_catalog_state(self, catalog_handler, fetch_end_column: str):
        try:
            job_state = catalog_handler.read_last_fetch_end_value_rdbms_audit_log(
                schema_name=self.source_schema_name,
                table_name=self.source_table_name,
                fetch_end_column=fetch_end_column,
            )
            if job_state:
                return [{"partition": job_state[0], "event_id": job_state[1]}]
        except Exception as exc:
            raise exceptions.BakuError("Could not fetch state from catalog.") from exc

    def db_reader_chunked_audit_table(
        self,
        fetch_start: dict,
        catalog_handler: CatalogHandler,
        source_latency: datetime,
        batch_id: str,
    ) -> Generator[tuple]:
        """
        New reader function for dealing with auditing.audit_log_dml tables
        Args:
            fetch_start:
            catalog_handler:
            source_latency:
            batch_id:

        Returns:

        """
        # get list of available audit log tables to process
        partition_start_date = fetch_start["partition"]
        current_event_id = fetch_start["event_id"]
        partitions_to_fetch = self.fetch_available_audit_partitions(
            partition_start_date=partition_start_date, source_latency=source_latency
        )
        self.logger.info(f"Partitions to extract: {', '.join(partitions_to_fetch)}")
        if not partitions_to_fetch:
            self.logger.warning("Audit log has no partitions yet. Please ensure service is operational")

        conditions = [
            *self.source_where_conditions,
            f"{self.SOURCE_LATENCY_COLUMN} < '{source_latency}'::{self.SOURCE_LATENCY_COLUMN_TYPE}",
        ]

        partition_dates_searched = []
        rows_remaining = self.batch_size

        for audit_log_partition in partitions_to_fetch:
            if self.rows_extracted >= self.batch_size:
                self.logger.info("job limit of rows fetched reached")
                break

            self.logger.info(f"Fetching data from partition: {audit_log_partition}")
            partition_dates_searched.append(audit_log_partition.split("audit_log_dml_")[1].replace("_", "-"))
            # the first partition should be the last partition we fetched data from
            # extract data from a partition
            batch_count = 0
            query = f"""
                SELECT {', '.join(self.source_columns)}
                FROM {audit_log_partition}
                WHERE event_id > {current_event_id}
                AND {' AND '.join([c for c in conditions if c])}
                ORDER BY event_id ASC
                LIMIT {rows_remaining}
            """
            self.source_cursor.execute(query)
            for record in self.source_cursor.fetchall():
                record["batch_id"] = batch_id
                yield record
                batch_count += 1
                current_event_id = max(record["event_id"], current_event_id)

            self.rows_extracted += batch_count
            rows_remaining -= batch_count

            if batch_count < self.batch_size:
                self.logger.info(
                    f"audit partition '{audit_log_partition}' fully extracted. Rows fetched: {self.rows_extracted}"
                )
                # reset for each partition we process
                # TODO: check if this should be reset in the last iteration
                current_event_id = self.EVENT_ID_START
                continue

        # TODO: if no rows are found persist the end state to the rdbms_state table
        if self.rows_extracted == 0:
            # update catalog with search result if there were no successful batch extractions
            # we can only do this on the final iteration because we need to wait to make sure no catalog entries are written
            # i.e., if we update this and the job breaks before writing to the file catalog we will lose data
            if not partition_dates_searched:
                self.logger.warning("Could not extract last partition from empty partition_dates_searched")
            else:
                last_partition_searched = max(partition_dates_searched)
                if last_partition_searched is not partition_start_date:
                    # save the state because we reached a new partition but did not extract any data from it
                    # we want to restart from the start of this partition
                    last_search_state = [{"partition": last_partition_searched, "event_id": self.EVENT_ID_START}]
                else:
                    last_search_state = [
                        {"partition": last_partition_searched, "event_id": fetch_start[partition_start_date]}
                    ]
                catalog_handler.update_rdbms_state(fetch_end=json.dumps(last_search_state, default=str))
                self.logger.info(
                    f"""
                    No records found for partition {last_partition_searched} with newer a fetch value than:
                    {last_search_state}, source_latency: {source_latency}
                """
                )

    def fetch_auditing_start_point(self) -> str:
        """
        return the first table with auditing records of the target table

        We use "in" rather than "=" for the (edge) case that we want to extract multiple target tables from audit_log_dml
        This means we want to support the edge cases of services with more than one schema too
        """
        target_schemas_str = "', '".join(self.audit_log_target_schemas)
        target_objects_str = "', '".join(self.audit_log_target_tables)
        where_clause_target_schema = (
            f"AND affected_object_schema in ('{target_schemas_str}')" if target_schemas_str else ""
        )
        where_clause_target_object = (
            f"AND affected_object_name in ('{target_objects_str}')" if target_objects_str else ""
        )
        query = f"""
            SELECT MIN(transaction_timestamp)::DATE::TEXT AS partition_start
            FROM auditing.audit_log_ddl
            WHERE command = 'CREATE TABLE'
                AND affected_object_type = 'TABLE'
                {where_clause_target_schema}
                {where_clause_target_object}
        """
        self.logger.info(f"Running query: {query}")
        self.source_cursor.execute(query)
        result = self.source_cursor.fetchone()
        return result["partition_start"]

    def fetch_available_audit_partitions(self, partition_start_date: date, source_latency: datetime) -> list[str]:
        """Get all available auditing.audit_log_dml child tables with partition date greater than input date"""
        self.source_cursor.execute(
            f"""
                SELECT c.oid::regclass::text AS partition_name
                  FROM pg_namespace s
                  JOIN pg_class     p ON p.relnamespace = s.oid
                  JOIN pg_inherits  i ON p.oid = i.inhparent
                  JOIN pg_class     c ON c.oid = i.inhrelid
                 WHERE s.nspname = 'auditing'
                   AND p.relkind = 'r'
                   AND p.relname = 'audit_log_dml'
                   AND to_date(right(c.oid::regclass::text, 10), 'YYYY_MM_DD') >= '{str(partition_start_date)}'::DATE
                   AND to_date(right(c.oid::regclass::text, 10), 'YYYY_MM_DD') <= '{str(source_latency)}'::DATE
                 ORDER BY 1 ASC
                 LIMIT {self.partition_limit};
        """
        )
        partitions = self.source_cursor.fetchall()
        return [p["partition_name"] for p in partitions]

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
        # add some buffer time to `source_Latency`
        # we want to make sure no long running transactions sneak through on the boundaries
        source_latency_buffer = int(self.source_latency_interval_seconds) + self.SOURCE_LATENCY_ADDITIONAL_BUFFER
        try:
            query = (
                f"SELECT (CURRENT_TIMESTAMP - INTERVAL '{source_latency_buffer} SECONDS')"
                f"::{self.SOURCE_LATENCY_COLUMN_TYPE} AS source_latency;"
            )
            self.source_cursor.execute(query)
            result = self.source_cursor.fetchone()
            self.logger.debug(f"Look back calculated: {result['source_latency']}")
            return result["source_latency"]
        except Exception as err:
            self.source_cursor.close()
            self.source_connection.close()
            raise exceptions.BakuError("Could not get look back from source database", err) from err

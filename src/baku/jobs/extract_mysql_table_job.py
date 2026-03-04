"""
First iteration for append only extract from our new MySQL Mambu Replica
* Not intended to be the main db extraction script yet
* This will have some MySQL replica specific commands that should later be moved to a handler

"""

# Python Standard Library
import csv
import re
from collections.abc import Generator
from datetime import datetime
from time import time
from uuid import uuid4

# Baku Dependencies
from baku import exceptions
from baku.handlers.catalog import CatalogHandler
from baku.handlers.storage import StorageHandlerInterface
from baku.jobs import JobInterface


class ExtractMySQLTableJob(JobInterface):
    type = "extract-mysql-table-job"
    schema = {
        "$id": "extract-mysql-table-job",
        "properties": {
            "job_type": {"const": "ExtractMySQLTableJob"},
            "source": {
                "type": "object",
                "description": "MySQL database source configuration",
                "properties": {
                    "type": {"type": "string", "description": "Type of data source (e.g., 'db')"},
                    "service_name": {
                        "type": "string",
                        "description": "Service name referencing MySQL database in secrets configuration",
                    },
                },
            },
            "destination": {
                "type": "object",
                "description": "S3 destination configuration for extracted data",
                "properties": {
                    "type": {"type": "string", "description": "Type of destination (e.g., 'service')"},
                    "service_name": {
                        "type": "string",
                        "description": "Service name referencing S3 bucket in secrets configuration",
                    },
                },
            },
            "params": {
                "type": "object",
                "properties": {
                    "input": {
                        "type": "object",
                        "description": "MySQL table extraction input parameters",
                        "properties": {
                            "source_schema_name": {
                                "type": "string",
                                "description": "Name of the schema/database in MySQL",
                            },
                            "source_table_name": {"type": "string", "description": "Name of the table to extract"},
                            "source_columns": {
                                "type": "array",
                                "items": {"type": ["string", "null"]},
                                "description": "List of column names to extract from the source table",
                            },
                            "terminate_long_running_transactions": {
                                "type": "boolean",
                                "description": "Whether to terminate long-running transactions using the lrt_terminate procedure before extraction",
                            },
                            "cancel_excluded_users": {
                                "type": "array",
                                "items": {"type": ["string", "null"]},
                                "description": "List of user names to exclude from transaction termination",
                            },
                            "batch_size": {
                                "type": "integer",
                                "description": "Maximum number of records to extract per batch",
                            },
                            "fetch_column": {
                                "type": "string",
                                "description": "Column name used for incremental extraction (typically a timestamp or ID)",
                            },
                            "fetch_column_type": {
                                "type": "string",
                                "description": "Data type of the fetch column (e.g., 'datetime', 'int')",
                            },
                            "source_latency_column": {
                                "type": "string",
                                "description": "Column name used to apply source latency filtering",
                            },
                            "source_latency_column_type": {
                                "type": "string",
                                "description": "Data type of the source latency column (e.g., 'timestamptz', 'epoch', 'epoch_ms')",
                            },
                            "source_latency_interval_seconds": {
                                "type": "integer",
                                "description": "Number of seconds to subtract from current time to avoid extracting very recent data",
                            },
                            "lock_source_table": {
                                "type": "boolean",
                                "description": "Whether to acquire a read lock on the source table during extraction",
                            },
                            "default_fetch_start": {
                                "type": ["string", "number"],
                                "description": "Default starting value for fetch_column when no previous extraction exists",
                            },
                        },
                        "required": [
                            "source_table_name",
                            "source_schema_name",
                            "source_columns",
                            "batch_size",
                            "fetch_column",
                            "fetch_column_type",
                            "default_fetch_start",
                            "source_latency_column",
                            "source_latency_interval_seconds",
                        ],
                    },
                    "output": {
                        "type": "object",
                        "description": "Output file format configuration",
                        "properties": {
                            "format": {"type": "string", "enum": ["csv"], "description": "Output file format (csv)"},
                            "delimiter": {
                                "type": "string",
                                "description": "Character used to separate fields in CSV output",
                            },
                            "quotechar": {
                                "type": "string",
                                "description": "Character used to quote fields containing special characters",
                            },
                            "header": {
                                "type": "boolean",
                                "description": "Whether to include column names as the first row",
                            },
                            "encoding": {
                                "type": "string",
                                "enum": ["utf8"],
                                "description": "Character encoding for the output file",
                            },
                            "compression": {
                                "type": "string",
                                "enum": ["gzip"],
                                "description": "Compression algorithm to apply to output file",
                            },
                            "data_level": {
                                "type": "string",
                                "description": "Data sensitivity classification level (e.g., 'level_3', 'level_4')",
                            },
                        },
                        "required": ["format", "delimiter", "quotechar", "header", "encoding", "data_level"],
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
      service_name: test_mysql_source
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
        fetch_column_type: datetime # include for when we need to distinguish int and date types
        default_fetch_start: 2010-01-01 00:00:00
        source_latency_column: UPDATED_ETL
        source_latency_interval_seconds: 60 # seconds
        lock_source_table: true
        #cancel_transactions: skip for now (not going to use it on Mambu replica)
      output:
        format: csv
        delimiter: "\t"
        quotechar: '"'
        header: false
        encoding: utf8
        compression: gzip
        data_level: level_3
    """

    def _parse_input(self):
        self.source_db = self.params["source"]["service_name"]
        self.baku_s3 = self.params["destination"]["service_name"]

        # input params
        self.input_params = self.params["params"]["input"]

        self.source_table_name = self.input_params["source_table_name"]
        self.source_schema_name = self.input_params["source_schema_name"]
        self.source_columns = self.input_params["source_columns"]
        self.batch_size = self.input_params["batch_size"]
        self.fetch_column = self.input_params["fetch_column"]
        self.fetch_column_type = self.input_params["fetch_column_type"]
        self.default_fetch_start = self.input_params["default_fetch_start"]

        self.source_latency_column = self.input_params["source_latency_column"]
        self.source_latency_column_type = self.input_params.get("source_latency_column_type", "timestamptz")
        self.source_latency_interval_seconds = self.input_params["source_latency_interval_seconds"]
        self.lock_source_table = self.input_params.get("lock_source_table", False)
        self.cancel_excluded_users = self.input_params.get("cancel_excluded_users", [])

        self.full_load = self.input_params.get("full_load", False)

        # https://github.com/n26/data-engineering-tools/blob/master/automation/limit_transaction_lifetime/mysql-install-lrt.sql
        self.terminate_long_running_transactions = self.input_params.get("terminate_long_running_transactions", False)
        if not isinstance(self.terminate_long_running_transactions, bool):
            raise exceptions.InvalidArgumentError(
                f'Parameter "terminate_long_running_transactions" accepts only boolean type. Got: {self.terminate_long_running_transactions}'  # noqa: B950
            )

        self.output_config = self.params["params"]["output"]
        self.data_level = self.output_config["data_level"]

    def _run(self):  # noqa: C901
        # setup handlers
        s3_handler = self.secrets_handler.get_service(self.baku_s3, self.env_config, mode="write")
        catalog_handler = CatalogHandler(
            self.env_config,
            self.metadata_handler,
            self.pipeline_name,
            self.pipeline_id,
            self.pipeline_lock_key,
            self.name,
            self.id,
        )
        mysql_handler = self.secrets_handler.get_service(self.source_db, self.env_config)

        try:
            connection = mysql_handler.connect()
            connection.set_character_set("utf8mb4")
            cursor = connection.cursor()
            cursor.execute("SET NAMES utf8mb4;")
            cursor.execute("SET CHARACTER SET utf8mb4;")
            cursor.execute("SET character_set_connection=utf8mb4;")
        except Exception as err:
            raise exceptions.BakuError("Could not get connection to source database", err) from err

        try:
            query_time_buffer = f"SELECT DATE_SUB(SYSDATE(), INTERVAL {self.source_latency_interval_seconds} SECOND) AS `source_latency` ;"  # noqa: B950
            cursor.execute(query_time_buffer)
            result = cursor.fetchone()
            source_latency = result["source_latency"]
            if self.source_latency_column_type == "epoch_ms":
                source_latency = source_latency.timestamp() * 1000
            elif self.source_latency_column_type == "epoch":
                source_latency = source_latency.timestamp()
        except Exception as err:
            raise exceptions.BakuError("Could not get source_latency from source database", err) from err

        if self.lock_source_table:
            self.logger.info(f"Acquiring read lock on table: `{self.source_schema_name}`.`{self.source_table_name}`")
            try:
                cursor.execute("SET autocommit=0;")
                cursor.execute(f"LOCK TABLES `{self.source_schema_name}`.`{self.source_table_name}` READ;")
            except Exception as err:
                cursor.close()
                connection.close()
                raise exceptions.BakuError("Could not acquire lock on source table", err) from err

        elif self.terminate_long_running_transactions:
            self._terminate_long_running_transactions(connection, cursor)

        # fetch start is the ending point of the last iteration or the default
        fetch_start_tuple = catalog_handler.read_last_fetch_end_value(
            schema_name=self.source_schema_name,
            table_name=self.source_table_name,
            fetch_type=self.fetch_column_type,
            default_value=self.default_fetch_start,
        )
        fetch_start = fetch_start_tuple[0]

        fetch_end_query = f"""
            SELECT MAX({self.fetch_column}) AS `fetch_end`
            FROM (
                SELECT `{self.fetch_column}`
                FROM `{self.source_schema_name}`.`{self.source_table_name}`
                WHERE {self.fetch_column} > '{fetch_start}'
                    AND {self.source_latency_column} < '{source_latency}'
                ORDER BY {self.fetch_column} ASC
                LIMIT {self.batch_size}
            ) batch;
        """
        try:
            fetch_end_start = time()

            # Don't execute the fetch_end_query on full load, set fetch end to the current time to:
            # enter the loading block
            if self.full_load:
                fetch_end = time()
            else:
                cursor.execute(fetch_end_query)
                result = cursor.fetchone()
                fetch_end = result["fetch_end"]

            duration = time() - fetch_end_start
            self._update_event_info(fetch_end_query_seconds=round(duration, 4))
        except Exception as err:
            cursor.close()
            connection.close()
            raise exceptions.BakuError(
                f"Could not get fetch_end value from source DB. Failed query: {fetch_end_query}", err
            ) from err

        # if fetch end is null then we didn't find any records to extract (can be caused by source_latency)
        if fetch_end:
            query_start = time()

            batch_query = f"""SELECT {", ".join(self.source_columns)}
            FROM `{self.source_schema_name}`.`{self.source_table_name}`"""
            # Omit the WHERE clause if we're doing a full load
            if not self.full_load:
                batch_query = f"""{batch_query} WHERE {self.fetch_column} > '{fetch_start}'
                AND   {self.fetch_column} <= '{fetch_end}'
                ORDER BY {self.fetch_column} ASC;
                """

            try:
                cursor.execute(batch_query)
            except Exception as err:
                cursor.close()
                connection.close()
                raise exceptions.BakuError(
                    f"Could not run query to fetch batch from source. Query: {batch_query}"
                ) from err

            batch_id = uuid4()
            if (self.fetch_column_type in ["datetime", "timestamp", "timestamptz"]) & (
                isinstance(fetch_start, datetime)
            ):
                csv_name_fetch_start_str = f"{fetch_start:%Y_%m_%d_%H_%M_%S}"
            else:
                csv_name_fetch_start_str = fetch_start

            # adjust path according to source_latency_column_type
            date_part = None
            if self.source_latency_column_type == "epoch_ms":
                date_part = f"{datetime.fromtimestamp(source_latency / 1000):%Y_%m_%d}"
            elif self.source_latency_column_type == "epoch":
                date_part = f"{datetime.fromtimestamp(source_latency):%Y_%m_%d}"
            else:
                date_part = f"{source_latency:%Y_%m_%d}"

            csv_file_path = (
                f"s3://{s3_handler.bucket_name}/{s3_handler.default_prefix}/"
                f"rdbms/{self.pipeline_name}/{self.name}/"
                f"{self.data_level}/{date_part}/"
                f"{self.source_table_name}_{csv_name_fetch_start_str}_{batch_id}.csv"
            )

            if "compression" in self.output_config.keys():
                compression_ext = {"gzip": ".gz"}
                csv_file_path = csv_file_path + compression_ext[self.output_config["compression"]]

            try:
                db_reader = fetch_results(src_cursor=cursor, arraysize=10000, release_lock=self.lock_source_table)
                num_records, actual_fetch_end = csv_writer(
                    storage_handler=s3_handler,
                    data_reader=db_reader,
                    output_file_name=csv_file_path,
                    fields=self.source_columns,
                    csv_delimiter=self.output_config["delimiter"],
                    quotechar=self.output_config["quotechar"],
                    header=self.output_config["header"],
                    encoding=self.output_config["encoding"],
                    fetch_column=self.fetch_column,
                    fetch_column_type=self.fetch_column_type,
                    batch_id=str(batch_id),
                    escapechar=self.output_config.get("escapechar", "\\"),
                    full_load=self.full_load,
                )
                duration = time() - query_start
                self._update_event_info(batch_query_seconds=round(duration, 4))
                self.logger.info(
                    f"Wrote {num_records} to {csv_file_path}. Actual fetch end value: {actual_fetch_end}. Duration: {duration} seconds"  # noqa: B950
                )
            except Exception as err:
                raise exceptions.BakuError(
                    f"Could not fetch and write the batch to S3. Batch query: {batch_query}", err
                ) from err
            finally:
                connection.close()

            # prepare catalog entries
            rdbms_metadata = {
                "catalog_type": "RDBMS",
                "schema_name": self.source_schema_name,
                "table_name": self.source_table_name,
                "fetch_start": str(fetch_start),
                "fetch_end": str(actual_fetch_end),
                "fetch_type": self.fetch_column_type,
                "num_records": num_records,
                "metadata": {"db_type": "MySQL"},
                "source_latency": str(source_latency),
            }

            s3_metadata = {
                "catalog_type": "S3",
                "bucket": s3_handler.bucket_name,
                "file_path": csv_file_path,
                "data_level": self.data_level,
                "batch_id": batch_id,
                "metadata": {"num_records": num_records},
            }
            try:
                catalog_handler.write_catalog_entry(
                    source_metadata=rdbms_metadata,
                    source_ids=None,
                    destination_metadata=s3_metadata,
                    check_pipeline_lock=True,
                )
            except Exception as err:
                raise exceptions.BakuError("Could not write catalog entries", err) from err
        else:
            self.logger.info(f"No records found with newer fetch value: {fetch_start}")

    def _terminate_long_running_transactions(self, connection, cursor):
        # TRY to cancel long running transactions
        # if we cannot cancel them due to a migration or similar running then abort
        # https://github.com/n26/data-engineering-tools/blob/master/tools/dba/automation/limit_transaction_lifetime/mysql-install-lrt.sql
        self.logger.debug("Preparing to run long session termination function")
        user_exclusion_list = ", ".join(self.cancel_excluded_users)

        try:
            query = "CALL mysql.lrt_terminate(%s, %s)"
            cursor.execute(query, (self.source_latency_interval_seconds, user_exclusion_list))
            rows = cursor.fetchall()
            for row in rows:
                if row[0] == 1:
                    self.logger.info("Terminated: %s", row[1])
                else:
                    self.logger.error("Could not terminate query: %s", row[1])
        except Exception as err:
            cursor.close()
            connection.close()
            raise exceptions.BakuError("Could not terminate long running transactions") from err


def fetch_results(src_cursor, arraysize=10000, release_lock=False):
    while True:
        results = src_cursor.fetchmany(arraysize)
        if not results:
            if release_lock:
                src_cursor.execute("COMMIT;")
                src_cursor.execute("UNLOCK TABLES;")
            src_cursor.close()
            return
        yield from results


def csv_writer(
    storage_handler: StorageHandlerInterface,
    data_reader: Generator,
    output_file_name: str,
    fields: list[str],
    csv_delimiter: str,
    quotechar: str,
    header: bool,
    encoding: str,
    fetch_column: str,
    fetch_column_type: str,
    batch_id: str,
    quoting=csv.QUOTE_MINIMAL,
    escapechar="\\",
    full_load=False,
):
    clean_fields = clean_field_names(fields)

    # just some value to start counting the maximum value comparisons
    # covers int, integer, bigint
    if "int" in fetch_column_type:
        actual_fetch_end = 0
    # covers datetime, timestamp or timestamptz
    elif ("time" in fetch_column_type) or ("date" in fetch_column_type):
        actual_fetch_end = datetime.min
    else:
        raise exceptions.InvalidArgumentError(
            f"Parameter for fetch end calculation does not match. Got fetch_colum_type value: {fetch_column_type}"
        )

    clean_fields.append("batch_id")
    with storage_handler.open(output_file_name, mode="w", newline="", encoding=encoding) as csvfile:
        try:
            writer = csv.DictWriter(
                csvfile,
                delimiter=csv_delimiter,
                quotechar=quotechar,
                quoting=quoting,
                fieldnames=clean_fields,
                escapechar=escapechar,
            )
            if header:
                writer.writeheader()
            num_records = 0
            for record in data_reader:
                if not full_load:
                    actual_fetch_end = max(record[fetch_column], actual_fetch_end)
                record["batch_id"] = batch_id
                writer.writerow(record)
                num_records += 1
        except Exception as exc:
            raise Exception(f"Failed storing record with id: {record.get('id')}") from exc
    return num_records, actual_fetch_end


def clean_field_names(fields: list[str]) -> list[str]:
    """
    Cleans provided column set so it would match with record dictionary representation coming from MySql extraction
    """
    clean_fields = []
    expression_regex = re.compile("(^.+\\sAS\\s)(\\w+$)")

    for field in fields:
        # dict returned from MySQL client strips backticks from fields specified in the source_columns like this: `UPDATED_ETL`
        # removing ticks to match the source field names with dictionary keys returned from MySql extraction
        if field[0] == "`" and field[-1] == "`":
            field = field.replace("`", "")

        # Look for the source expression alias ~ anything after the AS keyword
        if source_field_expression := expression_regex.search(field):
            field = source_field_expression[2]

        clean_fields.append(field)

    return clean_fields

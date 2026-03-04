# Python Standard Library
import itertools
from time import time

# Baku Dependencies
from baku import exceptions
from baku.handlers.catalog.catalog_handler import CatalogHandler
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.db.postgresql_handler import PostgreSQLHandler
from baku.handlers.storage import AWSS3Handler
from baku.jobs import JobInterface
from baku.jobs.utils import perform_data_quality_checks
from baku.utils import retry

DATABASE_BATCH_ID_COLUMN_NAME = "etl_batch_id"
DEFAULT_WRITE_MODE = "append"


class CopyFileToPostgresqlJob(JobInterface):
    """
    Copy files registered in the s3_catalog to a destination PostgreSQL table

    Example job:
    -----------
      import-to-postgres:
        job_type: CopyFileToPostgresqlJob
        depends_on: []
        source:
          type: service
          service_name: baku_s3
        destination:
          service_name: fcp_datastore
        params:
          schema_name: public                       -> 1
          table_name: test_table                    -> 2
          source_pipeline_name: Some_Test_Pipeline  -> 3
          source_job_name: some-job                 -> 4
          data_quality_checks:                      -> 5
            source_count_check:                     -> 5.1
              on_failure: 'warning'                 -> 5.2
          max_records_per_batch: 200000             -> 6
          max_files_per_batch: 5                    -> 7
          write_mode: merge                         -> 8
          sort_column: updated                      -> 9
          copy_columns:                             -> 10
            - id
            - field_1
            - field_2
            - batch_id
          input:                                    -> 11
            format: CSV
            delimiter: "\t"
            quotechar: '"'
            nullchar: "\\N"
            header: true
            encoding: UTF8
    """

    # Helpers:
    # -------
    # 1&2 target schema and table for COPY command
    # 3 Lookup source pipeline
    # 4 Lookup source job(s)
    # 5 Perform DQ check after upload files to Postgres
    #   5.1 DQ name (reserved word)
    #   5.2 DQ arguments
    # 6 Optional limit records processed per batch (default is 20000000 here)
    # 7 Optional limit files processed per batch (default is 5 here)
    # 8 Write mode
    # 9 Column used to sort records during deduplicate step in Merge operation
    # 10 Specify columns for COPY command
    # 11 Options for COPY command. See PostgreSQL Copy template and docs for more info

    type = "postgresql-copy"
    schema = {
        "$id": "postgresql-copy",
        "properties": {
            "job_type": {
                "const": "CopyFileToPostgresqlJob",
                "description": "Job type identifier, must be 'CopyFileToPostgresqlJob'",
            },
            "depends_on": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of job names that must complete successfully before this job runs",
            },
            "source": {
                "type": "object",
                "description": "Source S3 storage configuration for file retrieval",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured source service",
                    },
                },
                "required": ["service_name"],
            },
            "destination": {
                "type": "object",
                "description": "Destination PostgreSQL database configuration",
                "properties": {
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
                    "schema_name": {
                        "type": "string",
                        "description": "Target PostgreSQL schema name",
                    },
                    "table_name": {
                        "type": "string",
                        "description": "Target PostgreSQL table name",
                    },
                    "source_pipeline_name": {
                        "type": "string",
                        "description": "Name of the pipeline that created the source files",
                    },
                    "source_job_name": {
                        "type": ["array", "string"],
                        "description": "Name of the job(s) that created the source files (string or list)",
                    },
                    "max_records_per_batch": {
                        "type": "integer",
                        "description": "Maximum number of records to process per batch, defaults to 20,000,000",
                    },
                    "max_files_per_batch": {
                        "type": "integer",
                        "description": "Maximum number of files to process per batch, defaults to 5",
                    },
                    "data_quality_checks": {
                        "type": "object",
                        "description": "Data quality validation checks to perform after loading",
                        "properties": {
                            "source_count_check": {
                                "type": "object",
                                "description": "Validates that record counts match between source and destination",
                            },
                        },
                        "additionalProperties": False,
                    },
                    "write_mode": {
                        "type": "string",
                        "enum": ["append", "merge"],
                        "default": DEFAULT_WRITE_MODE,
                        "description": "Write mode: 'append' adds new rows, 'merge' upserts based on primary keys",
                    },
                    "copy_columns": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of column names to copy from source files to destination table",
                    },
                    "input": {
                        "type": "object",
                        "description": "Input file format configuration",
                        "properties": {
                            "format": {
                                "type": "string",
                                "enum": ["csv", "parquet"],
                                "description": "Input file format",
                            },
                            "header": {
                                "type": "boolean",
                                "description": "Whether the CSV file has a header row",
                            },
                            "delimiter": {
                                "type": "string",
                                "description": "CSV field delimiter character (e.g., '\\t' for tab)",
                            },
                            "quotechar": {
                                "type": "string",
                                "description": "CSV quote character for escaping delimiters within fields",
                            },
                            "nullchar": {
                                "type": "string",
                                "description": "Character sequence representing NULL values in the CSV",
                            },
                            "encoding": {
                                "type": "string",
                                "description": "Character encoding of the input file (e.g., 'UTF8')",
                            },
                        },
                        "required": [
                            "delimiter",
                            "format",
                            "quotechar",
                            "nullchar",
                            "header",
                            "encoding",
                        ],
                    },
                    "output": {
                        "type": "object",
                        "description": "Output format configuration",
                        "properties": {
                            "format": {
                                "type": "string",
                                "enum": ["csv", "parquet"],
                                "description": "Output file format",
                            },
                        },
                    },
                },
                "required": [
                    "schema_name",
                    "table_name",
                    "source_pipeline_name",
                    "source_job_name",
                    "copy_columns",
                    "input",
                ],
                "if": {"properties": {"write_mode": {"const": "merge"}}},
                "then": {
                    "properties": {
                        "sort_column": {
                            "type": "string",
                            "description": "Column name used to determine record priority during deduplication in merge mode",
                        },
                    },
                    "required": ["sort_column"],
                },
            },
        },
        "required": ["job_type", "depends_on", "source", "destination", "params"],
    }

    def _parse_input(self):
        # get services from job config
        self.source_name = self.params["source"]["service_name"]
        self.destination_name = self.params["destination"]["service_name"]
        self.environment = self.env_config["environment"]
        self.schema_name = f'{self.params["params"]["schema_name"]}'
        self.table_name = self.params["params"]["table_name"]
        self.destination_table = f"{self.schema_name}.{self.table_name}"
        self.source_pipeline_name = self.params["params"]["source_pipeline_name"]
        self.label = self.params["params"].get("label", None)
        self.confirm_copies = self.params["params"].get("confirm_copies", True)

        # read source job name and convert to tuple
        # source_job_name input can be string or list in the yaml
        self.source_job_name = self.params["params"]["source_job_name"]
        if isinstance(self.source_job_name, str):
            self.source_job_name = [
                self.source_job_name,
            ]

        # default 20,000,000
        self.max_records_per_batch = self.params["params"].get("max_records_per_batch", 20000000)
        # default 5
        self.max_files_per_batch = self.params["params"].get("max_files_per_batch", 5)
        self.input_spec = self.params["params"]["input"]
        self.write_mode = self.params["params"].get("write_mode", DEFAULT_WRITE_MODE)
        self.sort_column = self.params["params"].get("sort_column")
        # Default 30 days for normal operations. During pipeline versioning/backfills,
        # the automation generators will temporarily set this to 9999 to ensure all
        # historical data is captured while old and new versions run in parallel.
        self.max_file_age_days = self.params["params"].get("max_file_age_days", 30)

        # DQ parameters
        self.data_quality_checks = self.params["params"].get("data_quality_checks")

    @retry()
    def _run(self):  # noqa: C901
        s3_handler = self.secrets_handler.get_service(self.source_name, self.env_config)
        destination_db = self.secrets_handler.get_service(self.destination_name, self.env_config)
        catalog_handler = self._get_catalog_handler()

        # Delete unconfirmed copies if there is any.
        if self.confirm_copies:
            self._check_unconfirmed_copies(catalog_handler, destination_db)

        # TODO: Change CatalogHandler to return named tuples or dictionaries.
        file_columns = ["id", "bucket", "file_path", "cumulative_sum", "batch_id", "updated", "fetch_end"]
        files_to_process = catalog_handler.get_s3_files_to_process(
            source_pipeline_name=self.source_pipeline_name,
            source_job_name=self.source_job_name,
            max_files_per_batch=self.max_files_per_batch,
            max_records_per_batch=self.max_records_per_batch,
            label=self.label,
            max_file_age_days=self.max_file_age_days,
        )
        files_to_process = [dict(zip(file_columns, file, strict=False)) for file in files_to_process]

        num_records = max([f["cumulative_sum"] for f in files_to_process] + [0])
        self._update_event_info(records_to_copy=num_records, files_to_copy=len(files_to_process))

        if self.data_quality_checks is not None:
            perform_data_quality_checks(
                self.data_quality_checks,
                table_schema=self.schema_name,
                table_name=self.table_name,
                catalog_handler=catalog_handler,
                logger=self.logger,
                num_records_copied=num_records,
                source_ids=[file["id"] for file in files_to_process],
            )

        if len(files_to_process) == 0:
            self.logger.warning(f"Did not find any files to process: {files_to_process}")
        else:
            self.logger.info(f"Processing {len(files_to_process)} files with total records: {num_records}")

            if self.write_mode.lower() == "merge":
                self._merge(
                    db=destination_db,
                    files=files_to_process,
                    s3_handler=s3_handler,
                    table=self.destination_table,
                    catalog=catalog_handler,
                )
            elif self.write_mode.lower() == "append":
                self._append(
                    db=destination_db,
                    files=files_to_process,
                    s3_handler=s3_handler,
                    table=self.destination_table,
                    catalog=catalog_handler,
                )
            else:
                raise exceptions.BakuError(f"'{self.write_mode}' is not a valid write_mode")

            self._update_event_info(confirmed_records=num_records)

            fetch_end_list = [f["fetch_end"] for f in files_to_process if f["fetch_end"]]
            if len(fetch_end_list) > 0:
                last_fetch_end = max(fetch_end_list)
                self._update_event_info(last_fetch_end=last_fetch_end)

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

    def _append(
        self, db: PostgreSQLHandler, files: list, s3_handler: AWSS3Handler, table: str, catalog: CatalogHandler
    ):
        """Copies the content of a file into a table.

        @returns: The number of rows inserted in the table.
        """
        # connect to db
        db.connect()
        # init record count
        num_records_copied = 0
        total_duration = 0
        for file in files:
            try:
                # Write the catalog with default status UNCONFIRMED
                catalog.write_catalog_entry(
                    source_metadata={"catalog_type": "S3"},
                    source_ids=[file["id"]],
                    destination_metadata={
                        "catalog_type": "Postgresql_Copy",
                        "db_config_name": self.destination_name,
                        "destination_db_name": db.db_name(),
                        "destination_table": self.destination_table,
                        "bucket": file["bucket"],
                        "file_path": file["file_path"],
                    },
                    check_pipeline_lock=True,
                )
            except Exception as err:
                raise exceptions.BakuError(f"Could not write catalog entries: {err}.") from err

            # copy the actual file
            rows_copied, duration = self._run_copy(
                destination_db=db,
                file_to_load=file["file_path"],
                s3_handler=s3_handler,
                dest_table=table,
            )
            num_records_copied += rows_copied
            total_duration += duration
        try:
            db.commit()
        except Exception as err:
            raise exceptions.QueryError(f"Commit of transaction failed {err}") from err

        self._update_event_info(records_copied=num_records_copied, copy_seconds=round(total_duration, 4))

        # Set the catalog entries with status CONFIRMED
        try:
            updated_catalog_entries = catalog.set_postgresql_copy_catalog_job_to_confirmed(
                num_records_copied=num_records_copied,
                check_pipeline_lock=True,
            )
            self.logger.info(f"Confirmed {len(updated_catalog_entries)} catalog entries. {updated_catalog_entries}")
        except Exception as err:
            raise exceptions.BakuError(f"Could not update catalog entries to CONFIRMED: {err}") from err

        return num_records_copied

    def _merge(self, db: PostgreSQLHandler, files: list, s3_handler: AWSS3Handler, table: str, catalog: CatalogHandler):
        """Copies the contents of a file into a table keeping the latest state of each row.
        @see: https://www.postgresql.org/docs/current/sql-insert.html#SQL-ON-CONFLICT

        1- Creates temporary table with same configurations as destination table.
        2- Load the data from the file into temporary table.
        3- Get PKs and available columns from destination table.
        4- Use INSERT ON CONFLICT to load data from temporary table into destination table.

        @returns: The number of rows inserted or updated in the table.
        """
        tmp_table = f"tmp_{table.replace('.', '_')}"
        db.connect()
        db.execute(
            f"""
            CREATE TEMPORARY TABLE {tmp_table} (
                LIKE {table}
                EXCLUDING CONSTRAINTS
                INCLUDING DEFAULTS
                INCLUDING IDENTITY
                INCLUDING STATISTICS
                INCLUDING STORAGE
            );
        """
        )

        # init record count
        num_records_copied = 0
        total_duration = 0
        # copy to temp table
        for file in files:
            rows_copied, duration = self._run_copy(
                destination_db=db,
                file_to_load=file["file_path"],
                s3_handler=s3_handler,
                dest_table=tmp_table,
            )
            num_records_copied += rows_copied
            total_duration += duration

        self._update_event_info(records_copied=num_records_copied, copy_seconds=round(total_duration, 4))

        # fmt: off
        pks = list(
            itertools.chain.from_iterable(
                itertools.chain.from_iterable(
                    db.execute(
                        f"""
                            SELECT a.attname AS column_name
                            FROM pg_index i
                            JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey)
                            WHERE i.indrelid = '{table}' :: REGCLASS AND i.indisprimary;
                        """
                    )
                )
            )
        )

        # in case there are no pks
        if len(pks) == 0:
            raise exceptions.BakuError("Merge mode expects primary key constraints in the target table")

        columns = next(
            db.execute(
                f"""
                    SELECT column_name
                    FROM information_schema.columns
                    WHERE (table_schema||'.'||table_name)='{table}'
                    ORDER BY ordinal_position;
                """,
                chunksize=PostgreSQLHandler.CHUNKSIZE
            ))
        # fmt: on

        columns_assigment = [f'"{c[0]}" = EXCLUDED."{c[0]}"' for c in columns]
        upsert_statement = f"""
            INSERT INTO {table}
                SELECT {', '.join([f'"{c[0]}"' for c in columns])}
                FROM (
                         SELECT *, ROW_NUMBER() OVER (PARTITION BY {','.join(pks)} ORDER BY {self.sort_column} DESC) AS row_num
                         FROM {tmp_table}
                     ) t
                where row_num = 1
            ON CONFLICT ({','.join(pks)}) DO UPDATE
            SET {', '.join(columns_assigment)};
        """

        db.execute(upsert_statement, statement_timeout=3600000)

        try:
            db.commit()
        except Exception as err:
            raise exceptions.QueryError(f"Commit of transaction failed {err}") from err

        # Write to the catalog with status CONFIRMED
        destination_metadata = {
            "catalog_type": "Postgresql_Copy",
            "db_config_name": self.destination_name,
            "destination_db_name": db.db_name(),
            "destination_table": self.destination_table,
        }
        source_metadata = {"catalog_type": "S3"}
        try:
            catalog.write_catalog_entry(
                source_metadata=source_metadata,
                source_ids=[file["id"] for file in files],
                destination_metadata=destination_metadata,
                check_pipeline_lock=True,
            )
            updated_catalog_entries = catalog.set_postgresql_copy_catalog_job_to_confirmed(
                num_records_copied=num_records_copied,
                check_pipeline_lock=True,
            )
            self.logger.info(f"Confirmed {len(updated_catalog_entries)} catalog entries. {updated_catalog_entries}")
        except Exception as err:
            raise exceptions.BakuError(f"Could not write catalog entries: {err}. {destination_metadata}") from err

        return num_records_copied

    def _run_copy(
        self, destination_db: PostgreSQLHandler, file_to_load: str, s3_handler: AWSS3Handler, dest_table: str
    ) -> int:
        """
        Copy in regular way without using any extension
        Args:
            destination_db:
            file_to_load:
            s3_handler:

        Return:
            Tuple with number of rows copied and the time it took to copy.
            (rows_copied, duration)
        """
        try:
            copy_start = time()
            copy_curs = destination_db.copy_from(
                file_path=file_to_load,
                dest_table=dest_table,
                columns=self.params["params"]["copy_columns"],
                sep=self.params["params"]["input"]["delimiter"],
                format=self.params["params"]["input"]["format"],
                quote=self.params["params"]["input"]["quotechar"],
                null=self.params["params"]["input"]["nullchar"],
                header=self.params["params"]["input"]["header"],
                encoding=self.params["params"]["input"]["encoding"],
                autocommit=False,
                open_fn=s3_handler.open,
            )
            rows_copied = copy_curs.rowcount
            duration = time() - copy_start
            return rows_copied, duration
        except Exception as err:
            self.logger.error(f"COPY for file: {file_to_load}")
            self._update_event_info(exception_reason=str(err))
            raise exceptions.QueryError(f"COPY failed for: {file_to_load}") from err

    def _check_unconfirmed_copies(self, catalog_handler: CatalogHandler, destination_db: RDBHandlerInterface):
        """Check the existence of unconfirmed copies; clean up if any.
        TODO: if we ever add an upsert operation within this job then the copy confirmation is not idempotent
        """
        unconfirmed_copies = catalog_handler.get_unconfirmed_postgresql_copy_entries()
        if len(unconfirmed_copies) > 0:
            try:
                self.logger.info(
                    f"Deleting {len(unconfirmed_copies)} S3 files from {self.destination_table} in PostgreSQL DB"
                )
                # TODO: change to dict or nampedtuple cursor for the handler, idx #5 is currently batch_id
                unconfirmed_batches = tuple(row[4] for row in unconfirmed_copies)
                n_unconfirmed_records = sum(int(row[5]) for row in unconfirmed_copies)
                self._update_event_info(num_unconfirmed_records=n_unconfirmed_records)
                # The strategy here is to try delete any rows with batch_ids from an unconfirmed copy
                # This covers both success and failure of the COPY but is more expensive and will cause double loads sometimes
                delete_start = time()
                delete_query = f"DELETE FROM {self.destination_table} WHERE {DATABASE_BATCH_ID_COLUMN_NAME} in %s;"
                destination_db.execute(
                    delete_query, vars=(unconfirmed_batches,), autocommit=False, statement_timeout=10800000
                )

                self._update_event_info(rs_unconfirmed_delete_seconds=round(time() - delete_start, 4))
                # delete entries from Postgres copy catalog and mapping table (not the S3 catalog)
                # using set here since there can be multiple batch_ids loader per manifest / pg catalog id
                pg_copy_catalog_ids = tuple(set(row[0] for row in unconfirmed_copies))
                deleted_ids = catalog_handler.delete_unconfirmed_postgresql_copy_entries(
                    postgresql_catalog_ids=pg_copy_catalog_ids, check_pipeline_lock=True
                )
                self.logger.info(f"Deleted {len(deleted_ids)} unconfirmed copies from Baku catalog")
                self._update_event_info(n_unconfirmed_batches_deleted=len(unconfirmed_batches))
            except Exception as err:
                raise exceptions.BakuError(
                    f"Error cleaning up {len(unconfirmed_copies)} `UNCONFIRMED` copy jobs"
                ) from err

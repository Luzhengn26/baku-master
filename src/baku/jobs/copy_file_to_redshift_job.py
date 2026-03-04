# Python Standard Library
import itertools
import json
from datetime import UTC, datetime
from functools import cached_property
from time import time

# Baku Dependencies
from baku import exceptions
from baku.handlers.catalog.catalog_handler import CatalogHandler
from baku.handlers.db import RedshiftHandler
from baku.handlers.storage import AWSS3Handler
from baku.jobs import JobInterface
from baku.jobs.utils import perform_data_quality_checks
from baku.utils import retry


class CopyFileToRedshiftJob(JobInterface):
    """
    Example job:
    -----------

    import-to-redshift:
      job_type: CopyFileToRedshiftJob
      depends_on:
        - transform-to-csv
      source:
        service_name: baku_s3_streams
      destination:
        service_name: redshift_dwh
      params:
        schema_name: etl_reporting
        table_name: http_requests_log
        manifest_path: customer_http_request/level_3/manifest/     -> 1
        source_pipeline_name: Baku_Local_Test_HTTP_Request_Extract -> 2
        source_job_name: transform-to-csv                          -> 3
        data_quality_checks:                                       -> 4
            source_count_check:                                    -> 4.1
                on_failure: 'warning'                              -> 4.2
        max_files_per_batch: 10                                    -> 5
        max_records_per_batch: 10000000                            -> 6
        copy_args:
          - MANIFEST
          - STATUPDATE ON                                          -> 7
          - COMPUPDATE OFF                                         -> 8
          - EMPTYASNULL                                            -> 9
          - FILLRECORD                                             -> 10
        copy_columns:                                              -> 11
          - user_agent
          - user_ip
          - user_id
          - user_locale
          - device_token
          - method
          - path
          - seconds
          - nanos
          - batch_id
        input:
          format: csv
          delimiter: "\t"
          quotechar: '"'
          header: false
          encoding: UTF8
          compression: GZIP
          nullchar: \\N                                            -> 12
    """

    # Helpers:
    # -------
    # 1 Put the manifest somewhere closer to base path of the relevant files
    # 2 Lookup source pipeline
    # 3 Lookup source job
    # 4 Perform DQ check after upload files to RedShift
    #   4.1 DQ name (reserved word)
    #   4.2 DQ arguments
    # 5 Number of files to copy/write to manifest
    # 6 Optional limit records processed per batch (default is 20000000 here)
    # 7 Run analyze after COPY
    # 8 Analyze and change column compression during loading
    # 9 Indicates if empty CHAR and VARCHAR fields loaded as NULL (Other data types, are always loaded with NULL)
    # 10 Allow missing columns to be loaded as NULLs
    # 11 Specify columns since we will rely on a default etl_updated
    # 12 Loads fields that match 'nullchar' as NULL, where 'nullchar' can be any string, Redshift escapes data
    #    during their read for COPY command. Therefore for a true \N nullchar in the transformed files, one
    #    would have to specify \\N here. Fortunately, Redshift defaults to \N and/or \\N when nullchar is not
    #    specified. Therefore when using a regular \N in the transform job, one doesn't have to specify this
    #    parameter.

    type = "redshift-copy"
    schema = {
        "$id": "redshift-copy",
        "type": "object",
        "properties": {
            "job_type": {
                "const": "CopyFileToRedshiftJob",
                "description": "Job type identifier, must be 'CopyFileToRedshiftJob'",
            },
            "depends_on": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of job names that must complete successfully before this job runs",
            },
            "on_failure": {
                "type": "string",
                "enum": ["fail", "continue", "warning"],
                "description": "Action when job fails: 'fail' stops pipeline, 'continue' proceeds without error, 'warning' continues with warning state",
            },
            "source": {
                "type": "object",
                "description": "S3 source configuration for files to copy",
                "properties": {
                    "type": {"const": "service"},
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured S3 service where source files are stored",
                    },
                },
                "required": ["service_name"],
                "additionalProperties": False,
            },
            "destination": {
                "type": "object",
                "description": "Redshift destination configuration",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured Redshift database service",
                    },
                    "labels": {
                        "type": "object",
                        "default": {},
                        "description": "Key-value pairs added as query comments for tracking and auditing",
                    },
                },
                "required": ["service_name"],
                "additionalProperties": False,
            },
            "params": {
                "type": "object",
                "properties": {
                    "schema_name": {
                        "type": "string",
                        "description": "Target Redshift schema name",
                    },
                    "table_name": {
                        "type": "string",
                        "description": "Target Redshift table name",
                    },
                    "manifest_path": {
                        "type": "string",
                        "description": "S3 path where manifest file will be written (should be close to base path of relevant files)",
                    },
                    "source_pipeline_name": {
                        "type": "string",
                        "description": "Name of pipeline that produced the source files",
                    },
                    "source_job_name": {
                        "type": ["array", "string"],
                        "description": "Name(s) of job(s) within source pipeline that produced files",
                    },
                    "label": {
                        "type": ["string", "null"],
                        "description": "Optional label for catalog entries to distinguish different loads",
                    },
                    "confirm_copies": {
                        "type": "boolean",
                        "default": True,
                        "description": "Verify that all files in manifest were successfully loaded (default: true)",
                    },
                    "max_files_per_batch": {
                        "type": "integer",
                        "description": "Maximum number of files to copy in a single batch (helps manage memory and transaction size)",
                    },
                    "max_records_per_batch": {
                        "type": "integer",
                        "description": "Maximum number of records to process in a single batch (default: 20,000,000)",
                    },
                    "data_quality_checks": {
                        "type": "object",
                        "description": "Data quality validation checks to perform after loading",
                        "properties": {
                            "source_count_check": {
                                "type": "object",
                                "description": "Verify source record count matches destination count",
                            }
                        },
                        "additionalProperties": False,
                    },
                    "copy_args": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Additional arguments passed to Redshift COPY command (e.g., MANIFEST, STATUPDATE ON, COMPUPDATE OFF, EMPTYASNULL, FILLRECORD)",
                    },
                    "copy_columns": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of column names to copy from source files to destination table (allows for default columns like etl_updated)",
                    },
                    "input": {
                        "type": "object",
                        "description": "Input file format specification",
                        "properties": {
                            "format": {
                                "type": "string",
                                "enum": ["csv", "parquet"],
                                "description": "Input file format: 'csv' or 'parquet'",
                            },
                            "header": {
                                "type": "boolean",
                                "description": "Whether input files have header row (CSV only)",
                            },
                            "delimiter": {
                                "type": "string",
                                "description": "Field delimiter character (CSV only, e.g., '\\t' for tab, ',' for comma)",
                            },
                            "quotechar": {
                                "type": "string",
                                "description": "Quote character for escaping delimiters (CSV only, e.g., '\"')",
                            },
                            "nullchar": {
                                "type": "string",
                                "description": "Character sequence representing NULL values (e.g., '\\\\N'). Redshift escapes during read, so use '\\\\N' for literal '\\N' in files",
                            },
                            "encoding": {
                                "type": "string",
                                "description": "Character encoding (e.g., 'UTF8')",
                            },
                            "compression": {
                                "type": "string",
                                "description": "Compression algorithm (e.g., 'GZIP', 'BZIP2')",
                            },
                        },
                        "required": [
                            "delimiter",
                            "format",
                            "quotechar",
                            "header",
                            "encoding",
                        ],
                    },
                },
                "required": [
                    "schema_name",
                    "table_name",
                    "manifest_path",
                    "source_pipeline_name",
                    "source_job_name",
                    "copy_args",
                    "copy_columns",
                    "input",
                ],
            },
        },
        "required": ["job_type", "depends_on", "source", "destination", "params"],
        "additionalProperties": False,
    }

    def _parse_input(self):
        # get services from job config
        self.source_name = self.params["source"]["service_name"]
        self.destination_name = self.params["destination"]["service_name"]
        self.destination_labels = self.params["destination"].get("labels", {})
        self.schema_name = f'{self.params["params"]["schema_name"]}'
        self.table_name = self.params["params"]["table_name"]
        self.destination_table = f"{self.schema_name}.{self.table_name}"
        self.manifest_path = self.params["params"]["manifest_path"]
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

        self.max_files_per_batch = self.params["params"].get("max_files_per_batch", 50)
        # default 20,000,000
        self.max_records_per_batch = self.params["params"].get("max_records_per_batch", 20000000)
        self.copy_columns = self.params["params"]["copy_columns"]
        self.input_spec = self.params["params"]["input"]
        # Default 30 days for normal operations. During pipeline versioning/backfills,
        # the automation generators will temporarily set this to 9999 to ensure all
        # historical data is captured while old and new versions run in parallel.
        self.max_file_age_days = self.params["params"].get("max_file_age_days", 30)

        # DQ parameters
        self.data_quality_checks = self.params["params"].get("data_quality_checks")

    @retry()
    def _run(self):  # noqa: C901
        # TODO: how to use psycopg2.extras.RealDictCursor?
        # TODO: abstract this logic
        if self.confirm_copies:
            self._check_unconfirmed_copies()

        files_to_process = self.catalog_handler.get_s3_files_to_process(
            source_pipeline_name=self.source_pipeline_name,
            source_job_name=self.source_job_name,
            max_files_per_batch=self.max_files_per_batch,
            label=self.label,
            max_records_per_batch=self.max_records_per_batch,
            max_file_age_days=self.max_file_age_days,
        )

        num_records = max([f[3] for f in files_to_process] + [0])
        self._update_event_info(records_to_copy=num_records)

        if len(files_to_process) == 0:
            self.logger.warning(f"Did not find any files to process: {files_to_process}")
        else:
            self.logger.info(f"Processing {len(files_to_process)} files with total records: {num_records}")

        self._update_event_info(files_to_copy=len(files_to_process))

        if len(files_to_process) > 0:
            manifest_url = ""
            label_suffix = ""
            try:
                if self.label is not None:
                    label_suffix = "_" + self.label
                full_manifest_path = (
                    f"s3://{self.s3_handler.bucket_name}/{self.s3_handler.default_prefix}/{self.manifest_path}"
                )
                manifest_file_name = f"{datetime.now(UTC):%Y_%m_%d_%H_%M}_{self.pipeline_name}{label_suffix}.manifest"
                manifest_url = f"{full_manifest_path}/{manifest_file_name}"
                manifest = create_manifest_file(files_to_process)
                with self.s3_handler.open(manifest_url, "w") as fout:
                    fout.write(manifest)
            except Exception as err:
                raise exceptions.BakuError(f"Unable to write manifest to S3: {manifest_url}, error: {err}") from err

            # First write the catalog with default status UNCONFIRMED
            destination_metadata = {
                "catalog_type": "Redshift_Copy",
                "destination_table": self.destination_table,
                "manifest_url": manifest_url,
            }
            source_metadata = {"catalog_type": "S3"}
            source_ids = [file[0] for file in files_to_process]
            try:
                self.catalog_handler.write_catalog_entry(
                    source_metadata=source_metadata,
                    source_ids=source_ids,
                    destination_metadata=destination_metadata,
                    check_pipeline_lock=True,
                )
            except Exception as err:
                raise exceptions.BakuError(f"Could not write catalog entries: {err}") from err

            self.logger.info(f"COPYing manifest file: {manifest_url}")
            try:
                copy_start = time()
                self.redshift_handler.copy_from(
                    file_path=manifest_url,
                    dest_table=self.destination_table,
                    format=self.params["params"]["input"]["format"],
                    # parameters below should be optional
                    sep=self.params["params"]["input"].get("delimiter"),
                    quote=self.params["params"]["input"].get("quotechar"),
                    header=self.params["params"]["input"].get("header"),
                    encoding=self.params["params"]["input"].get("encoding"),
                    compression=self.params["params"]["input"].get("compression"),
                    null=self.params["params"]["input"].get("nullchar", None),
                    # common parameters to all formats
                    columns=self.params["params"]["copy_columns"],
                    open_fn=self.s3_handler.open,  # seems to be required by Postgres handler
                    copy_args=self.params["params"].get("copy_args"),
                )
                duration = time() - copy_start
                self._update_event_info(files_copied=len(files_to_process), copy_seconds=round(duration, 4))

            except Exception as err:
                self.logger.error(f"COPY for manifest: {manifest_url} failed: {err}")
                self._update_failed_copy_info()
                raise exceptions.QueryError(f"COPY failed for: {manifest_url}") from err

            # get num rows copied and the last copy id
            try:
                result = self.redshift_handler.execute("SELECT PG_LAST_COPY_ID(), PG_LAST_COPY_COUNT();")
                copy_id, num_records_copied = next(result)[0]
            except Exception as err:
                raise exceptions.BakuError(f"Could not fetch CONFIRMED rows copied: {err}") from err

            if self.data_quality_checks is not None:
                perform_data_quality_checks(
                    self.data_quality_checks,
                    table_schema=self.schema_name,
                    table_name=self.table_name,
                    catalog_handler=self.catalog_handler,
                    logger=self.logger,
                    num_records_copied=num_records_copied,
                    source_ids=source_ids,
                )

            # Set CONFIRMED
            try:
                updated_catalog_entries = self.catalog_handler.set_redshift_catalog_job_to_confirmed(
                    copy_id,
                    num_records_copied,
                    check_pipeline_lock=True,
                )
                self.logger.info(f"Confirmed {len(updated_catalog_entries)} catalog entries. {updated_catalog_entries}")
            except Exception as err:
                raise exceptions.BakuError(f"Could not update catalog entries to CONFIRMED: {err}") from err

            self._update_event_info(confirmed_records=num_records)

            fetch_end_list = [f[6] for f in files_to_process if f[6]]
            if len(fetch_end_list) > 0:
                last_fetch_end = max(fetch_end_list)
                self._update_event_info(last_fetch_end=last_fetch_end)
        else:
            self.logger.info("Skipped COPY, no files found")

    def _update_failed_copy_info(self) -> None:
        # Step 1: get stl_load_errors info --
        query = """
            SELECT
                e.filename,
                e.starttime as load_error_dttm,
                e.line_number,
                e.colname,
                e.position,
                e.type,
                e.col_length,
                e.err_code,
                coalesce(ec.err_reason, 'Unknown error, please report to #data-baku') as err_reason
            FROM stl_load_errors e
            LEFT JOIN admin.ref_load_error_code ec
                ON ec.err_code = e.err_code
            WHERE e.session = PG_BACKEND_PID();
        """
        result = self.redshift_handler.execute(query)

        # check if there are no rows found
        if result is None:
            self.logger.info("Unable to get session information")
            return

        # create empty list of errors
        load_errors = []

        # convert list of list of tuples to list of tuples
        result = itertools.chain.from_iterable(result)

        for row in result:
            # Step 2: Add all the error related info to job_event_log --
            load_errors.append(
                {
                    "transformed_file": row[0].strip(),
                    "load_error_dttm": str(row[1]),  # to make datetime object serializable
                    "line_number": row[2],
                    "colname": row[3].strip(),
                    "position": row[4],
                    "type": row[5].strip(),
                    "col_length": row[6].strip(),
                    "err_code": row[7],
                    "err_reason": row[8],
                }
            )

        self._update_event_info(load_errors=load_errors)

    def _check_unconfirmed_copies(self) -> None:
        """Check the existence of unconfirmed copies; clean up if any."""
        unconfirmed_copies = self.catalog_handler.get_unconfirmed_redshift_copies()
        if len(unconfirmed_copies) > 0:
            try:
                self.logger.info(
                    f"Deleting {len(unconfirmed_copies)} S3 files from {self.destination_table} in Redshift"
                )
                # TODO: change to dict or nampedtuple cursor for the handler, idx #5 is currently batch_id
                unconfirmed_batches = tuple(row[5] for row in unconfirmed_copies)
                n_unconfirmed_records = sum(int(row[6]) for row in unconfirmed_copies)
                self._update_event_info(rs_num_unconfirmed_records=n_unconfirmed_records)
                # The strategy here is to try delete any rows with batch_ids from an unconfirmed copy
                # This covers both success and failure of the COPY but is more expensive and will cause double loads sometimes
                rs_delete_start = time()
                rs_delete_query = f"DELETE FROM {self.destination_table} WHERE batch_id in %s;"
                self.redshift_handler.execute(rs_delete_query, vars=(unconfirmed_batches,))

                self._update_event_info(rs_unconfirmed_delete_seconds=round(time() - rs_delete_start, 4))
                # delete entries from Redshift catalog and mapping table (not the S3 catalog)
                # using set here since there can be multiple batch_ids loader per manifest / rs catalog id
                rs_catalog_ids = tuple(set(row[0] for row in unconfirmed_copies))
                deleted_ids = self.catalog_handler.delete_unconfirmed_redshift_copy_entries(
                    redshift_catalog_ids=rs_catalog_ids, check_pipeline_lock=True
                )
                self.logger.info(f"Deleted {len(deleted_ids)} unconfirmed copies from Baku catalog")
                self._update_event_info(n_unconfirmed_batches_deleted=len(unconfirmed_batches))
            except Exception as err:
                raise exceptions.BakuError(
                    f"Error cleaning up {len(unconfirmed_copies)} `UNCONFIRMED` copy jobs"
                ) from err

    @cached_property
    def s3_handler(self) -> AWSS3Handler:
        handler = self.secrets_handler.get_service(self.source_name, self.env_config, mode="write")
        assert isinstance(handler, AWSS3Handler)
        return handler

    @cached_property
    def redshift_handler(self) -> RedshiftHandler:
        handler = self.secrets_handler.get_service(service_name=self.destination_name, env_config=self.env_config)
        handler.update_labels(
            app="baku",
            pipeline_name=self.pipeline_name,
            pipeline_id=self.pipeline_id,
            job_name=self.name,
            job_id=self.id,
            destination_table=self.destination_table,
        )
        handler.update_labels(**self.destination_labels)
        assert isinstance(handler, RedshiftHandler)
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


def create_manifest_file(file_list: list[tuple]) -> str:
    """Verbose."""
    entries = []
    for file in file_list:

        if "s3://" in file[2]:
            s3_location = file[2]
        else:
            s3_location = f"s3://{file[1]}/{file[2]}"

        # TODO adjust to k,v pairs after DWH-5206
        content_length = file[-1]
        format = file[-2]

        if format == "parquet":
            entries.append({"url": s3_location, "mandatory": True, "meta": {"content_length": int(content_length)}})
        else:
            entries.append({"url": s3_location, "mandatory": True})
    manifest = {"entries": entries}
    # TODO: may need to tweak this to match the manifest example/spec exactly
    return json.dumps(manifest, indent=2)

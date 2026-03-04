"""Job that uses google sheets handler to fetch data from google sheets and dump in S3 bucket."""

# Python Standard Library
import csv
import hashlib
import json
import uuid
from datetime import date, datetime, timedelta
from typing import AnyStr

# Baku Dependencies
from baku import exceptions
from baku.handlers.catalog import CatalogHandler
from baku.handlers.db import DBHandlerInterface
from baku.handlers.google import GoogleSheetsHandler
from baku.handlers.storage import StorageHandlerInterface
from baku.jobs import JobInterface
from baku.utils import retry

from .formatter import aggregate_batch_format_requests, get_clear_requests, get_format_requests
from .validator import (
    add_timestamp,
    verify_column_names,
    verify_constraint_types,
    verify_header_types,
    verify_input_columns,
    verify_record_by_record_types,
    verify_records_by_null_constraints,
    verify_records_by_pk_constraints,
)


class ExtractGoogleSheetsJob(JobInterface):
    """Extract Google Sheets with gspread API."""

    type = "extract-google-sheets-job"
    schema = {
        "$id": "extract-google-sheets-job",
        "properties": {
            "job_type": {"const": "ExtractGoogleSheetsJob"},
            "depends_on": {"type": "array", "items": {"type": "string"}},
            "source": {
                "type": "object",
                "description": "Google Sheets API source configuration",
                "properties": {
                    "type": {"type": "string", "description": "Type of data source (e.g., 'service')"},
                    "service_name": {
                        "type": "string",
                        "description": "Service name referencing Google Sheets API credentials in secrets configuration",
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
                        "description": "Google Sheets extraction input parameters",
                        "properties": {
                            "sheet_id": {
                                "type": "string",
                                "description": "Google Sheets document ID from the spreadsheet URL",
                            },
                            "tab_name": {"type": "string", "description": "Name of the tab/worksheet to extract"},
                            "tab_columns": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Expected column names in the sheet",
                            },
                        },
                        "required": ["sheet_id", "tab_name", "tab_columns"],
                    },
                    "output": {"type": "object", "description": "Output file format configuration"},
                },
                "required": ["input", "output"],
            },
        },
        "required": ["job_type", "depends_on", "source", "destination", "params"],
    }

    # google sheets with more than 10000 rows are restricted to be formatted
    # to avoid crashing: https://github.com/n26/baku/pull/2552
    LIMIT_ROWS = 10000

    # In a batch only 100000 requests can be sent with gspread api
    BATCH_LIMIT = 100000

    # error tab name
    ERROR_TAB_NAME = "Errors"

    # module wise constant
    NUM_HEADER_ROWS = 4

    """
    S3 path: <bucket>/baku/<pipeline_name>/<job_name>/<data_level>/<report_type>/<import_date>/<resource>.csv.gz
    Example job:
    --------------
    source:
      type: service
      service_name: google_sheets
    destination:
      type: service
      service_name: baku_s3
    params:
      input:
        report_type: google_sheets
        timestamp_field_name: snapshot_time
        sheet_id: 1HMjaKxvG_SDE4lfN2xdMgDAb1AlSWtbk8Pl7mBAE278  # example sheet_id (https://docs.google.com/spreadsheets/d/<SHEET_ID>/edit#gid=0)  # noqa: B950
        tab_name: Sheet1
        tab_columns:
          - account_id
          - account_type
          - account_holder
          - account_opening_date
          - account_closing_date
        max_retry: 30
        error_retry_timeout_in_seconds: 5
        empty_retry_timeout_in_seconds: 10800
      output:
        format: csv
        delimiter: ","
        quotechar: '"'
        header: false
        encoding: utf8
        compression: gzip,
        data_level: level_3
    """

    def _parse_input(self):
        self.destination = self.params["destination"]["service_name"]
        self.source = self.params["source"]["service_name"]

        # input params
        self.report_type = self.params["params"]["input"]["report_type"]
        self.sheet_id = self.params["params"]["input"]["sheet_id"]
        self.tab_name = self.params["params"]["input"]["tab_name"]
        self.tab_columns = self.params["params"]["input"]["tab_columns"]
        self.interval = self.params["params"]["input"].get("frequency_hours", 5)

        # output params
        self.output_config = self.params["params"]["output"]
        self.data_level = self.output_config["data_level"]

    @staticmethod
    def _get_content_hash(records: list[dict]) -> str:
        json_string = json.dumps(records, sort_keys=True)
        md5_hash = hashlib.md5(json_string.encode()).hexdigest()
        return md5_hash

    def _get_latest_catalog_entry(self, catalog_handler) -> tuple:
        content_hash, latest_timestamp = (None, None)
        last_entry = catalog_handler.get_latest_api_entry(
            source_pipeline_name=self.pipeline_name,
            source_job_name=self.name,
            select="metadata -> 'tab_content_hash', metadata -> 'latest_timestamp'",
        )
        if last_entry:
            content_hash, latest_timestamp = last_entry
        return content_hash, latest_timestamp

    @retry()
    def _run(self):  # noqa: C901
        # initialize handlers.
        google_sheets_handler = self._get_google_sheets_handler()
        client_permit = google_sheets_handler.get_permission_type(self.sheet_id)

        if client_permit is not None:
            # get snapshot time
            current_timestamp = datetime.now()
            snapshot_time = current_timestamp.strftime("%Y-%m-%d %H:%M:%S%z")
            file_suffix = current_timestamp.strftime("%Y-%m-%d %H:%M:%S.%f%z").replace(" ", "T")

            # TODO: Need to update the intervals in future as a variables rather than a fixed value of 5
            # layman's term of time
            current_run_time = current_timestamp.strftime("%H:%M:%S")
            next_run_time = (current_timestamp + timedelta(hours=self.interval)).strftime("%H:%M:%S")

            # initialize other handlers
            catalog_handler = self._get_catalog_handler()
            s3_handler = self._get_s3_handler()

            # get write permit
            write_permit = client_permit in ["owner", "writer"]

            # get records from tab (read here once to reduce read requests)
            records = google_sheets_handler.get_tab_records(self.sheet_id, self.tab_name)
            if not records:
                self.logger.info(f"The {self.sheet_id}.{self.tab_name} is empty. Nothing to extract")
                return

            # check if the tab in the spreadsheet was changed (skip the extraction if no changes)
            current_hash = self._get_content_hash(records)
            latest_hash, latest_timestamp = self._get_latest_catalog_entry(catalog_handler)
            if latest_hash == current_hash:
                self.logger.info(
                    f"No changes are detected since the last extract {latest_timestamp}. Skipping the extract"
                )
                if write_permit:
                    self._clean_errors_tab(google_sheets_handler, current_run_time, next_run_time)
                return

            # get sheet metadata
            sheet_metadata = google_sheets_handler.get_sheet_metadata(self.sheet_id)
            tab_metadata = google_sheets_handler.get_tab_metadata(self.sheet_id, self.tab_name)

            # get errors tab if exists
            tab_names = google_sheets_handler.get_sheet_tab_names(self.sheet_id)
            if ExtractGoogleSheetsJob.ERROR_TAB_NAME not in tab_names:
                google_sheets_handler.add_tab_to_sheet(self.sheet_id, ExtractGoogleSheetsJob.ERROR_TAB_NAME)

            # don't format if it's the sheet contains more than 10000 rows:
            format_sheet = True
            if len(records) > ExtractGoogleSheetsJob.LIMIT_ROWS:
                format_sheet = False

            # Verify Structure
            # verify input column names
            input_col_verify = verify_input_columns(records, self.tab_columns)
            col_name_verify = verify_column_names(records)
            constraint_verify = verify_constraint_types(records)
            header_type_verify = verify_header_types(records)
            record_constraint_verify = verify_records_by_null_constraints(
                records, ExtractGoogleSheetsJob.NUM_HEADER_ROWS
            )
            record_type_verify = verify_record_by_record_types(records, ExtractGoogleSheetsJob.NUM_HEADER_ROWS)
            record_primary_key_verify = verify_records_by_pk_constraints(
                records, ExtractGoogleSheetsJob.NUM_HEADER_ROWS
            )

            # write to disc only if all the verifications are valid
            if (
                input_col_verify["verified"]
                and col_name_verify["verified"]
                and constraint_verify["verified"]
                and header_type_verify["verified"]
                and record_type_verify["verified"]
                and record_constraint_verify["verified"]
                and record_primary_key_verify["verified"]
            ):
                # Write to disk
                # get resource name: sheet_name + tab_name
                _resource_name = "_".join([sheet_metadata["sheet_title"], tab_metadata["tab_title"]])
                output_path = self._get_path(s3_handler.bucket_name, "_".join([_resource_name, file_suffix]))
                # get records to write
                row_wise_records = add_timestamp(records, snapshot_time)

                # get batch_id
                batch_id = self._get_batch_id()

                # write
                latest_timestamp, num_records = self._write(
                    storage_handler=s3_handler,
                    csv_reader=row_wise_records,
                    output_file_name=output_path,
                    fields=[],
                    csv_delimiter=self.output_config["delimiter"],
                    quotechar=self.output_config["quotechar"],
                    header=self.output_config["header"],
                    encoding=self.output_config["encoding"],
                    fetch_column="",
                    latest_timestamp=snapshot_time,
                    batch_id=batch_id,
                )
                self._update_event_info(resource=_resource_name, current_run=latest_timestamp, num_records=num_records)

                self._write_to_catalog(
                    catalog_handler,
                    s3_handler,
                    output_path,
                    snapshot_time,
                    num_records,
                    sheet_metadata,
                    tab_metadata,
                    current_hash,
                    batch_id,
                )

                if write_permit:
                    # if there are no errors, remove all kinds of formatting
                    # update errors tab
                    self._clean_errors_tab(google_sheets_handler, current_run_time, next_run_time)

                    # remove formatting done earlier
                    clear_requests = get_clear_requests(records, ExtractGoogleSheetsJob.NUM_HEADER_ROWS)

                    if format_sheet:
                        all_format_requests = aggregate_batch_format_requests(
                            tab_metadata, records, clear_requests, success=True
                        )
                        for _format in _chunks(all_format_requests):
                            google_sheets_handler.update_tab_by_batch(self.sheet_id, {"requests": _format})
            else:
                issues = f"""This sheet has formatting issues!
                \nIt may happen due to several reasons:
                \n\t1. wrong header names at columns: {col_name_verify["wrong_values"]}
                \n\t2. wrong header types at columns: {header_type_verify["wrong_values"]}
                \n\t3. wrong/unlisted column names at columns: {input_col_verify["wrong_values"]}
                \n\t4. wrong constraint types at columns: {constraint_verify["wrong_values"]}
                \n\t5. inconsistencies of values against marked header types at [(row, column)]: {record_type_verify["wrong_values"]}  # noqa: B950
                \n\t6. inconsistencies of values against marked header constraints at [(row, column)]: {record_constraint_verify["wrong_values"]}  # noqa: B950
                \n\t7. inconsistencies of values against marked primary keys at [(row, column)]: {record_primary_key_verify["wrong_values"]}  # noqa: B950
                \nIf you have write permissions then you can check the errors marked in Google Sheet
                """

                if write_permit:
                    # format the google sheet with all the errors found during verifications
                    format_requests = get_format_requests(
                        input_col_verify,
                        col_name_verify,
                        constraint_verify,
                        header_type_verify,
                        record_type_verify,
                        record_constraint_verify,
                        record_primary_key_verify,
                    )
                    if len(format_requests) > 0:
                        if format_sheet:
                            all_format_requests = aggregate_batch_format_requests(
                                tab_metadata, records, format_requests, success=False
                            )
                            for _format in all_format_requests:
                                google_sheets_handler.update_tab_by_batch(self.sheet_id, {"requests": _format})

                    # create a new tab with issues
                    google_sheets_handler.update_cell_in_tab(
                        self.sheet_id,
                        ExtractGoogleSheetsJob.ERROR_TAB_NAME,
                        "A1",
                        [
                            [
                                f"Errors occurred at UTC: {current_run_time}, next pipeline will run at UTC: {next_run_time}"
                            ]
                        ],
                    )
                    google_sheets_handler.update_cell_in_tab(
                        self.sheet_id, ExtractGoogleSheetsJob.ERROR_TAB_NAME, "A2", [[issues]]
                    )

                    # TODO: send email to prime stakeholder if there are errors in their google sheet

                # developers log for verifications
                raise exceptions.BakuError(issues)

    # generics --------------------------------------------------------------
    def _write(
        self,
        storage_handler: StorageHandlerInterface,
        csv_reader: list,
        output_file_name: str,
        fields: list[AnyStr],
        csv_delimiter: str,
        quotechar: str,
        header: bool,
        encoding: str,
        fetch_column: str,
        batch_id: str,
        latest_timestamp: datetime,
        quoting=csv.QUOTE_ALL,
    ):
        """Verbose."""
        with storage_handler.open(uri=output_file_name, mode="w") as fout:
            num_records = 0
            csv_writer = csv.writer(fout, delimiter=csv_delimiter, quotechar=quotechar, quoting=quoting)

            for record in csv_reader:
                record.extend([batch_id])
                csv_writer.writerow(record)
                num_records += 1

        return latest_timestamp, num_records

    def _write_to_catalog(
        self,
        catalog_handler,
        s3_handler,
        path,
        latest_timestamp,
        num_records,
        sheet_metadata,
        tab_metadata,
        tab_content_hash,
        batch_id,
    ):
        """Verbose."""
        # write catalog entry here
        catalog_handler.write_catalog_entry(
            source_metadata={
                "catalog_type": "API",
                "url": "",
                "query": "",
                "request_body": "",
                "response_body": "",
                "request_headers": "",
                "response_headers": "",
                "metadata": {
                    "latest_timestamp": latest_timestamp,
                    "sheet_id": sheet_metadata["sheet_id"],
                    "sheet_title": sheet_metadata["sheet_title"],
                    "sheet_url": sheet_metadata["sheet_url"],
                    "tab_title": tab_metadata["tab_title"],
                    "tab_id": tab_metadata["tab_id"],
                    "tab_num_rows": tab_metadata["row_count"],
                    "tab_num_cols": tab_metadata["col_count"],
                    "tab_num_rows_frozen": tab_metadata["frozen_row_count"],
                    "tab_num_cols_frozen": tab_metadata["frozen_col_count"],
                    "tab_content_hash": tab_content_hash,
                    "num_records": num_records,
                },
            },
            source_ids=None,
            destination_metadata={
                "catalog_type": "S3",
                "bucket": s3_handler.bucket_name,
                "file_path": path,
                "data_level": self.data_level,
                "batch_id": batch_id,
                "metadata": {
                    "latest_timestamp": latest_timestamp,
                    "num_records": num_records,
                },
            },
            check_pipeline_lock=False,
        )

    def _get_path(self, bucket_name, resource_name) -> str:
        """Get outpath in s3 bucket."""
        return (
            f"s3://{bucket_name}/baku/"
            f"{self.pipeline_name}/{self.name}/"
            f"{self.data_level}/{self.report_type}/{date.today().strftime('%Y-%m-%d')}/"
            f"{resource_name}.csv.gz"
        )

    def _get_batch_id(self) -> str:
        """Get unique batch id."""
        return str(uuid.uuid4())

    def _get_google_sheets_handler(self) -> GoogleSheetsHandler:
        """Get main google sheets handler."""
        handler = self.secrets_handler.get_service(self.source, self.env_config)
        handler.logger = self.logger
        return handler

    def _get_s3_handler(self) -> DBHandlerInterface:
        """Build a wrapper around the default s3 handler."""
        return self.secrets_handler.get_service(self.destination, self.env_config, mode="write")

    def _get_catalog_handler(self) -> CatalogHandler:
        """Build a wrapper around the default catalog handler."""
        return CatalogHandler(
            self.env_config,
            self.metadata_handler,
            self.pipeline_name,
            self.pipeline_id,
            self.pipeline_lock_key,
            self.name,
            self.id,
        )

    def _clean_errors_tab(self, google_sheets_handler: GoogleSheetsHandler, current_run_time: str, next_run_time: str):
        google_sheets_handler.update_cell_in_tab(
            self.sheet_id,
            ExtractGoogleSheetsJob.ERROR_TAB_NAME,
            "A1",
            [[f"No errors at UTC: {current_run_time}, next pipeline will run at UTC: {next_run_time}"]],
        )
        google_sheets_handler.update_cell_in_tab(self.sheet_id, ExtractGoogleSheetsJob.ERROR_TAB_NAME, "A2", [[""]])


def _chunks(values, n=ExtractGoogleSheetsJob.BATCH_LIMIT):
    """Yield successive n-sized chunks from list."""
    for i in range(0, len(values), n):
        yield values[i : i + n]

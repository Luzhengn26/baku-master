"""
Job that uses Stripe's APIs to download reports.

The API works asynchronously and requires two HTTP requests, one to generate the report
and other to download the results.

@see: https://stripe.com/docs/api/reporting/report_run
"""

# Python Standard Library
import csv
import time
import uuid
from collections.abc import Generator
from datetime import date, datetime, timedelta
from typing import AnyStr

# Third Party Dependencies
import pytz

# Baku Dependencies
from baku import exceptions
from baku.handlers.catalog import CatalogHandler
from baku.handlers.db import DBHandlerInterface
from baku.handlers.storage import StorageHandlerInterface
from baku.handlers.stripe import StripeHandler
from baku.jobs import JobInterface
from baku.utils import retry


class ExtractStripeReportsJob(JobInterface):
    type = "extract-stripe-reports-job"
    schema = {
        "$id": "extract-stripe-reports-job",
        "properties": {
            "job_type": {
                "const": "ExtractStripeReportsJob",
                "description": "Job type identifier, must be 'ExtractStripeReportsJob'",
            },
            "depends_on": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of job names that must complete successfully before this job runs",
            },
            "source": {
                "type": "object",
                "description": "Stripe API source configuration",
                "properties": {
                    "type": {
                        "type": "string",
                        "description": "Type of source connection",
                    },
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured Stripe service",
                    },
                },
                "required": ["type", "service_name"],
            },
            "destination": {
                "type": "object",
                "description": "S3 destination configuration for extracted reports",
                "properties": {
                    "type": {
                        "type": "string",
                        "description": "Type of destination connection",
                    },
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured S3 service",
                    },
                },
                "required": ["type", "service_name"],
            },
            "params": {
                "type": "object",
                "properties": {
                    "input": {
                        "type": "object",
                        "properties": {
                            "report_type": {
                                "type": "string",
                                "description": "Stripe report type (e.g., card_payments_fees.transaction_level.2)",
                            },
                            "use_connected_account": {
                                "type": "boolean",
                                "description": "Whether to use connected account",
                                "default": True,
                            },
                            "timestamp_field_name": {
                                "type": "string",
                                "description": "Name of timestamp field in the report for tracking progress",
                            },
                            "columns": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "List of column names to include in the report",
                            },
                            "start_filter": {
                                "type": "string",
                                "description": "Start timestamp filter in ISO-like format (e.g., 2020-06-01T16:00:00Z or 2020-06-01T16:00:00)",
                            },
                            "max_batch_hours": {
                                "type": "integer",
                                "description": "Maximum hours per batch extraction",
                            },
                            "max_retry": {
                                "type": "integer",
                                "description": "Maximum number of retries when checking report status",
                                "default": 30,
                            },
                            "error_retry_timeout_in_seconds": {
                                "type": "integer",
                                "description": "Seconds to wait between retries on error",
                                "default": 5,
                            },
                            "empty_retry_timeout_in_seconds": {
                                "type": "integer",
                                "description": "Seconds to wait before skipping empty batches",
                                "default": 10800,
                            },
                            "exclude_previous_days": {
                                "type": "integer",
                                "description": "Number of previous days to exclude from extraction",
                                "default": 0,
                            },
                        },
                        "required": ["report_type", "timestamp_field_name", "start_filter", "max_batch_hours"],
                    },
                    "output": {
                        "type": "object",
                        "properties": {
                            "format": {"type": "string", "const": "csv"},
                            "delimiter": {"type": "string"},
                            "quotechar": {"type": "string"},
                            "header": {"type": "boolean"},
                            "encoding": {"type": "string"},
                            "compression": {"type": "string", "enum": ["gzip"]},
                            "data_level": {"type": "string"},
                            "table_name": {"type": "string"},
                        },
                        "required": ["format", "delimiter", "quotechar", "header", "encoding", "data_level"],
                    },
                },
                "required": ["input", "output"],
            },
        },
        "required": ["job_type", "depends_on", "source", "destination", "params"],
    }

    """
    S3 path: <bucket>/baku/streams/<pipeline_name>/<job_name>/<data_level>/
                    <report_type>/<import_date>/<report_id>_<start_filter>_<stop_filter>.json.gz
    Example job:
    --------------
    source:
      type: service
      service_name: stripe_api
    destination:
      type: service
      service_name: baku_s3
    params:
      input:
        report_type: card_payments_fees.transaction_level.2
        use_connected_account: True
        timestamp_field_name: created
        columns:
            - created
            - amount
        start_filter: "2020-06-01T16:00:00Z" # Optional: If not given it will get the latest timestamp from catalog.
        max_batch_hours: 24
        max_retry: 30
        error_retry_timeout_in_seconds: 5
        empty_retry_timeout_in_seconds: 10800 # 3 hours
      output:
        format: csv
        delimiter: ","
        quotechar: '"'
        header: false
        encoding: utf8
        compression: gzip
        data_level: level_3
        table_name: stream_items
    """

    def _parse_input(self):
        self.destination = self.params["destination"]["service_name"]
        self.source = self.params["source"]["service_name"]

        # input params
        self.input_params = self.params["params"]["input"]
        self.report_type = self.input_params["report_type"]
        self.use_connected_account = self.input_params.get("use_connected_account", True)
        self.timestamp_field_name = self.input_params["timestamp_field_name"]
        self.columns = self.input_params.get("columns", [])
        self.start_filter = self.input_params["start_filter"]
        self.max_batch_hours = self.input_params["max_batch_hours"]
        self.max_retry = self.input_params.get("max_retry", 30)
        self.error_retry_timeout_in_seconds = self.input_params.get("error_retry_timeout_in_seconds", 5)
        self.empty_retry_timeout_in_seconds = self.input_params.get("empty_retry_timeout_in_seconds", 10800)
        self.exclude_previous_days = self.input_params.get("exclude_previous_days", 0)

        # output params
        self.output_config = self.params["params"]["output"]
        self.data_level = self.output_config["data_level"]

    @retry()
    def _run(self):
        # Initialize Handlers.
        s3_handler = self._get_s3_handler()
        stripe_handler = self._get_stripe_handler()
        catalog_handler = self._get_catalog_handler()

        # Get filters and validate limits.
        start_filter, stop_filter, filter_limit = self._get_time_filters(catalog_handler)
        if start_filter >= filter_limit:
            self.logger.warn(
                f"Reports only available through {filter_limit}. "
                f"Current start_filter is {start_filter}. "
                "Skipping."
            )
            return

        # Generate report
        stripe_report = stripe_handler.create_report(
            report_type=self.report_type,
            start=start_filter,
            stop=stop_filter,
            columns=self.columns,
            use_connected_account=self.use_connected_account,
        )
        report_id = stripe_report["response"]["body"]["id"]

        # Fetch status and upload to destination.
        # Since you have to wait for the report to be done, create a loop that tries N times for every T seconds
        for i in range(self.max_retry):
            stripe_report_status = stripe_handler.fetch_report_status(id=report_id)["response"]
            response_body = stripe_report_status["body"]

            if response_body["status"] == "succeeded":
                break
            elif response_body["status"] == "failed":
                raise exceptions.BakuError(f"Stripe report failed! report_id: {report_id}")
            else:
                if i == (self.max_retry - 1):  # Last try
                    raise exceptions.TimeoutError(
                        f"Stripe report timeout! report_id: {report_id}, status: {response_body['status']}"
                    )
                else:
                    self.logger.debug(f"Attempt {i} failed! Report with status: {response_body['status']}")
                    time.sleep(self.error_retry_timeout_in_seconds)

        report_url = response_body["result"]["url"]

        batch_id = self._get_batch_id()
        output_path = self._get_path(s3_handler.bucket_name, report_id, start_filter, stop_filter)
        latest_timestamp, num_records, last_stop = self._get_latest_report(catalog_handler)
        latest_timestamp, num_records = self._write(
            storage_handler=s3_handler,
            csv_reader=stripe_handler.read_report(report_url, self.timestamp_field_name),
            output_file_name=output_path,
            fields=[],
            csv_delimiter=self.output_config["delimiter"],
            quotechar=self.output_config["quotechar"],
            header=self.output_config["header"],
            encoding=self.output_config["encoding"],
            fetch_column="",
            batch_id=batch_id,
            latest_timestamp=latest_timestamp,
        )

        self.logger.debug(f"{num_records} records downloaded.")
        self.logger.debug(f"{latest_timestamp} latest timestamp downloaded.")

        # Register results in catalog.
        self._write_to_catalog(
            catalog_handler,
            s3_handler,
            stripe_report["request"],
            stripe_report_status,
            output_path,
            report_id,
            start_filter,
            stop_filter,
            num_records,
            latest_timestamp,
            batch_id,
        )

    def _get_time_filters(self, catalog_handler):
        latest, num_records, last_stop_filter = self._get_latest_report(catalog_handler)
        start_filter = latest + timedelta(seconds=1)
        stop_filter = latest + timedelta(hours=self.max_batch_hours)

        # In case no records were found in last report, check if its time to skip the batch and continue.
        if num_records == 0:
            if (datetime.now(pytz.utc) - latest).total_seconds() > self.empty_retry_timeout_in_seconds:
                self.logger.warn(
                    f"No records were found and timeout was reached. Skipping {self.max_batch_hours} hours."
                )
                start_filter = last_stop_filter
                stop_filter = start_filter + timedelta(hours=self.max_batch_hours)

        # When a limit in days is applied we must consider the
        # current timestamp in the beginning of the day to avoid problems with time.
        if self.exclude_previous_days > 0:
            now = datetime.now(pytz.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        else:
            now = datetime.now(pytz.utc)

        filter_limit = now - timedelta(days=self.exclude_previous_days)
        if stop_filter > filter_limit:
            self.logger.warn("Stripe API stop_filter is ahead of permitted limit or in the future.")
            stop_filter = filter_limit

        return start_filter, stop_filter, filter_limit

    def _get_path(self, bucket_name, report_id, start_filter, stop_filter):
        start_unixtime = int(start_filter.timestamp())
        stop_unixtime = int(stop_filter.timestamp())

        return (
            f"s3://{bucket_name}/baku/streams/"
            f"{self.pipeline_name}/{self.name}/"
            f"{self.data_level}/{self.report_type}/{date.today().strftime('%Y-%m-%d')}/"
            f"{report_id}_{start_unixtime}_{stop_unixtime}.csv.gz"
        )

    def _get_latest_report(self, catalog: CatalogHandler) -> str:
        latest_timestamp, num_records, last_stop = (None, None, None)
        last_entry = catalog.get_latest_api_entry(
            self.pipeline_name,
            self.name,
            select="metadata -> 'latest_timestamp', metadata -> 'num_records', metadata -> 'stop_filter'",
        )

        if last_entry is not None:
            latest_timestamp, num_records, last_stop = last_entry

        if latest_timestamp is not None:
            latest_timestamp = datetime.strptime(latest_timestamp, "%Y-%m-%dT%H:%M:%S%z")
            last_stop = datetime.strptime(last_stop, "%Y-%m-%dT%H:%M:%S%z")
            return latest_timestamp, num_records, last_stop
        else:
            self.logger.warn(f"Couldn't find any entry for {self.pipeline_name}/{self.name} in catalog")

            if self.start_filter is not None:
                self.logger.warn(f"Using default checkpoint from pipeline config. {self.start_filter}")
                last_stop = pytz.utc.localize(datetime.strptime(self.start_filter, "%Y-%m-%dT%H:%M:%S"))
                latest_timestamp = last_stop
                return latest_timestamp, num_records, last_stop

        raise exceptions.BakuError("Can't find latest Stripe import timestamp.")

    def _write_to_catalog(
        self,
        catalog_handler,
        s3_handler,
        stripe_report_request,
        stripe_report_response,
        path,
        report_id,
        start_filter,
        stop_filter,
        num_records,
        latest_timestamp,
        batch_id,
    ):
        # write catalog entry here
        catalog_handler.write_catalog_entry(
            source_metadata={
                "catalog_type": "API",
                "url": stripe_report_request.get("url"),
                "query": stripe_report_request.get("query"),
                "request_body": stripe_report_request.get("body"),
                "response_body": stripe_report_response.get("body"),
                "request_headers": stripe_report_request.get("headers"),
                "response_headers": stripe_report_response.get("headers"),
                "metadata": {
                    "start_filter": start_filter.strftime("%Y-%m-%dT%H:%M:%S%z"),
                    "stop_filter": stop_filter.strftime("%Y-%m-%dT%H:%M:%S%z"),
                    "latest_timestamp": latest_timestamp.strftime("%Y-%m-%dT%H:%M:%S%z"),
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
                    "num_records": num_records,
                    "latest_timestamp": latest_timestamp.strftime("%Y-%m-%dT%H:%M:%S%z"),
                },
            },
            check_pipeline_lock=False,
        )

    def _get_catalog_handler(self) -> CatalogHandler:
        """Wrapper to build a catalog handler and permit to easily override the handler"""
        return CatalogHandler(
            self.env_config,
            self.metadata_handler,
            self.pipeline_name,
            self.pipeline_id,
            self.pipeline_lock_key,
            self.name,
            self.id,
        )

    def _get_s3_handler(self) -> DBHandlerInterface:
        return self.secrets_handler.get_service(self.destination, self.env_config, mode="write")

    def _get_stripe_handler(self) -> StripeHandler:
        handler = self.secrets_handler.get_service(self.source, self.env_config)
        handler.logger = self.logger
        return handler

    def _get_batch_id(self) -> str:
        return str(uuid.uuid4())

    def _write(
        self,
        storage_handler: StorageHandlerInterface,
        csv_reader: Generator,
        output_file_name: str,
        fields: list[AnyStr],
        csv_delimiter: str,
        quotechar: str,
        header: bool,
        encoding: str,
        fetch_column: str,
        batch_id: str,
        latest_timestamp: datetime,
        quoting=csv.QUOTE_MINIMAL,
    ):
        is_reading_header = True  # First line in reader is always header.
        skip_write_header_flag = not header
        timestamp_field_index = 0

        with storage_handler.open(uri=output_file_name, mode="w") as fout:
            num_records = 0
            csv_writer = csv.writer(fout, delimiter=",", quotechar='"', quoting=quoting)

            for record in csv_reader:
                if is_reading_header:
                    timestamp_field_index = record.index(self.timestamp_field_name)
                    is_reading_header = False

                    if not skip_write_header_flag:
                        record.extend(["batch_id"])
                        csv_writer.writerow(record)
                else:
                    timestamp = record[timestamp_field_index]

                    # Make sure both timestamps are in UTC before comparing to each other.
                    utc_timestamp = timestamp.astimezone(pytz.utc)
                    utc_latest_timestamp = latest_timestamp.astimezone(pytz.utc)

                    latest_timestamp = max(utc_timestamp, utc_latest_timestamp)

                    record.extend([batch_id])
                    csv_writer.writerow(record)
                    num_records += 1

        return latest_timestamp, num_records

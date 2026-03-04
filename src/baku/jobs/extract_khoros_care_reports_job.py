# Python Standard Library
from contextlib import closing
from datetime import date, datetime
from functools import cached_property
from uuid import uuid4

# Baku Dependencies
from baku.handlers.catalog import CatalogHandler
from baku.handlers.khoros import KhorosCareHandler
from baku.handlers.storage import AWSS3Handler
from baku.jobs import JobInterface
from baku.utils import retry


class ExtractKhorosCareReportJob(JobInterface):
    """Extract Khoros Care reports from Khoros Care API.

    Example job configuration:
    --------------------------
    extract-khoros-customer-feedback:
        job_type: ExtractKhorosCareReportJob
        skip_job: False
        depends_on: []
        source:
          type: service
          service_name: khoros_care                         -> 1
        destination:
          type: service
          service_name: baku_s3                             -> 2
        params:
          input:
            report_name: incoming_post                      -> 3
            default_fetch_start: 1689811200000              -> 4
            max_batch_hours: 240                            -> 5
            latency_minutes: 5                              -> 6
            report_parameters:                              -> 7
              reportMetrics:
                - CONVERSATION_ID
                - CONVERSATION_WORK_QUEUE
                - CONVERSATION_PRIORITY
                ....
          output:
            data_level: level_3

    Explanation:
    ------------
    1. Configured Khoros Care service
    2. Configured storage service
    3. Report name from endpoint:
            ref: https://analytics-api.app.lithium.com/api/public/reports/report/{report_name}
    4. Default fetch timestamp in milliseconds
    5. [Optional] Maximum hours to extract within same pipeline run. Default value: 48
    6. [Optional] If the pipeline has almost caught up with the current time,
            then the delay allows the pipeline to keep lagging behind the current time
    7. [Optional] Report parameters according to API documentation
        ref: https://developer.khoros.com/khoroscaredevdocs/reference/analytics-reports-api-reference-overview
    """

    type = "extract-khoros-care-report-job"
    schema = {
        "$id": type,
        "properties": {
            "job_type": {
                "const": "ExtractKhorosCareReportJob",
                "description": "Job type identifier, must be 'ExtractKhorosCareReportJob'",
            },
            "depends_on": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of job names that must complete successfully before this job runs",
            },
            "source": {
                "type": "object",
                "description": "Khoros Care API source configuration",
                "properties": {
                    "type": {
                        "type": "string",
                        "description": "Type of source connection",
                    },
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured Khoros Care service",
                    },
                },
                "required": ["service_name"],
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
                "required": ["service_name"],
            },
            "params": {
                "type": "object",
                "properties": {
                    "input": {
                        "type": "object",
                        "description": "Khoros Care API extraction parameters",
                        "properties": {
                            "report_name": {
                                "type": "string",
                                "description": "Name of Khoros Care report to extract (e.g., 'conversations')",
                            },
                            "default_fetch_start": {
                                "type": "integer",
                                "description": "Default starting timestamp in milliseconds for first extraction",
                            },
                            "max_batch_hours": {
                                "type": "integer",
                                "description": "Maximum hours of data to extract within same pipeline run (default: 48)",
                            },
                            "latency_minutes": {
                                "type": "integer",
                                "description": "Delay in minutes to keep pipeline lagging behind current time for data consistency",
                            },
                            "use_body_parameters_in_api_request": {
                                "type": "boolean",
                                "default": False,
                                "description": "Whether to pass request parameters in the request body instead of query",
                            },
                            "report_parameters": {
                                "type": "object",
                                "description": "Additional report-specific parameters according to Khoros Care API documentation",
                            },
                        },
                        "required": ["report_name", "default_fetch_start"],
                    },
                    "output": {
                        "type": "object",
                        "description": "Output file format specification",
                        "properties": {
                            "data_level": {
                                "type": "string",
                                "description": "Data sensitivity classification level (e.g., 'level_3', 'level_4')",
                            },
                        },
                    },
                },
                "required": ["input", "output"],
            },
        },
        "required": ["job_type"],
    }

    DEFAULT_KHOROS_CARE_COMPANY_KEY = "n26"
    DEFAULT_REPORT_FORMAT = "csv"
    DEFAULT_MAX_BATCH_SIZE_HOURS = 2 * 24  # 2 days
    DEFAULT_LATENCY_MINUTES = 1  # 1 minute

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def _parse_input(self) -> None:
        self.source = self.params["source"]["service_name"]
        self.destination = self.params["destination"]["service_name"]

        # report parameters
        self.input_params = self.params["params"]["input"]
        self.report_name = self.input_params["report_name"]
        self.default_fetch_start = self.input_params["default_fetch_start"]
        self.max_batch_hours = self.input_params.get("max_batch_hours", self.DEFAULT_MAX_BATCH_SIZE_HOURS)
        self.latency_minutes = self.input_params.get("latency_minutes", self.DEFAULT_LATENCY_MINUTES)
        self.use_body_parameters_in_api_request = self.input_params.get("use_body_parameters_in_api_request", False)
        self.pipeline_report_parameters = self.input_params.get("report_parameters", {})

        # output params
        self.output_config = self.params["params"]["output"]
        self.data_level = self.output_config["data_level"]

        # default parameters
        self.request_body_parameters: None | dict = None
        self.request_query_parameters: None | dict = None

    @retry()
    def _run(self) -> None:
        # Define report parameters for API request
        start_time, end_time = self._get_start_end_period()
        self.pipeline_report_parameters = {
            "startTime": start_time,
            "endTime": end_time,
            "reportFormat": self.DEFAULT_REPORT_FORMAT,
            **self.pipeline_report_parameters,
        }

        # Some API endpoints requires to pass request parameters in the request body whereas except "companyKey" that
        # have to be a query parameter. Other endpoints don't support body request but only query parameters
        # ref: https://developer.khoros.com/khoroscaredevdocs/reference/reportsreportconversation_actions-1
        if self.use_body_parameters_in_api_request:
            self.request_body_parameters = self.pipeline_report_parameters
            self.request_query_parameters = self.default_query_parameters
        else:
            self.request_query_parameters = {**self.default_query_parameters, **self.pipeline_report_parameters}

        # Generate a report
        self.logger.info(
            f"Generating '{self.report_name}'. API request parameters: "
            f"\nRequest body = {self.request_body_parameters}"
            f"\nRequest query = {self.request_query_parameters}"
        )

        generate_report_response = self.khoros_handler.generate_report(
            report_name=self.report_name,
            query_params=self.request_query_parameters,
            body_params=self.request_body_parameters,
        )

        source_request_headers = generate_report_response.headers
        source_request_body = self.request_body_parameters
        source_request_query = self.request_query_parameters

        status_url = generate_report_response.json()["result"]["statusUrl"]

        # Check for the report status
        self.logger.info(f"Checking for the '{self.report_name}' report status")
        report_status_response = self.khoros_handler.get_report_download_url(status_url=status_url)

        response_headers = report_status_response.headers
        response_body = report_status_response.json()

        download_url = response_body["result"]["jobInfo"]["downloadUrl"]

        # Save report to s3 bucket
        self.logger.info(f"Report '{self.report_name}' is ready. Saving to the s3 bucket")
        report_s3_filepath = self._generate_report_path(
            workflow_id=response_body["result"]["jobInfo"]["workflowId"],
            start_time=self.pipeline_report_parameters["startTime"],
            end_time=self.pipeline_report_parameters["endTime"],
        )
        self._write_file_to_s3(download_url=download_url, destination_path=report_s3_filepath)

        # Add entries to the Baku catalogs
        self.catalog_handler.write_catalog_entry(
            source_metadata={
                "catalog_type": "API",
                "url": f"{self.khoros_handler.host}/{self.report_name}",
                "query": source_request_query,
                "request_body": source_request_body,
                "response_body": response_body,
                "request_headers": source_request_headers,
                "response_headers": response_headers,
                "metadata": {},
            },
            source_ids=None,
            destination_metadata={
                "catalog_type": "S3",
                "bucket": self.s3_handler.bucket_name,
                "file_path": report_s3_filepath,
                "data_level": self.data_level,
                "batch_id": str(uuid4()),
                "metadata": {},
            },
            check_pipeline_lock=False,
        )

    def _get_start_end_period(self) -> tuple[int, int]:
        """
        Returns start and end period for based either on catalog records or on the default value
        """
        if (
            latest_end_time_epoch_ts := self.catalog_handler.get_latest_api_entry(
                source_pipeline_name=self.pipeline_name,
                source_job_name=self.name,
                select="coalesce(query -> 'endTime', request_body -> 'endTime')",
            )
        ) is None:
            self.logger.info(
                f"No entries found in the API catalog for '{self.report_name}'. Use a default timestamp as start time."
            )
            start_time = self.default_fetch_start
        else:
            start_time = latest_end_time_epoch_ts[0]

        end_time = min(
            int((datetime.now().timestamp() - self.latency_minutes * 60) * 1000),  # current time - N minutes latency
            start_time + (self.max_batch_hours * 60 * 60 * 1000),  # start_time + N hours max
        )

        return start_time + 1, end_time

    def _generate_report_path(self, workflow_id: str, start_time: int, end_time: int) -> str:
        """
        Generates the path to a report on S3 bucket for given workflow ID, start time, and end time.

        Parameters:
            :param workflow_id: str - The ID of the workflow from Khoros API response
            :param start_time: str - The start time of the report.
            :param end_time: int - The end time of the report.
        """
        return (
            f"s3://{self.s3_handler.bucket_name}/baku/streams/"
            f"{self.pipeline_name}/{self.name}/"
            f"{self.data_level}/{self.report_name.split('/')[-1]}/{date.today().strftime('%Y-%m-%d')}/"
            f"{workflow_id}_{start_time}_{end_time}.{self.pipeline_report_parameters['reportFormat']}.gz"
        )

    def _write_file_to_s3(self, download_url: str, destination_path: str, chunk_size: int = 2**21) -> str:
        """
        Writes a file from the given Khoros downloadURL to S3 bucket at the destination_path.

        Parameters:
            :param download_url: str - The URL of the file to download.
            :param destination_path: str - The path in S3 storage to which the file should be uploaded.
            :param chunk_size: int - The size (in bytes_ of the data blocks to download at a time. 2 MB by default
        """
        with closing(self.khoros_handler.get_report_stream(download_url)) as f_in:
            with self.s3_handler.open(uri=destination_path, mode="w") as f_out:
                for batch in f_in.iter_content(chunk_size=chunk_size, decode_unicode=True):
                    f_out.write(batch)
        return destination_path

    @property
    def default_query_parameters(self) -> dict:
        return {
            "companyKey": self.DEFAULT_KHOROS_CARE_COMPANY_KEY,
        }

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

    @cached_property
    def khoros_handler(self) -> KhorosCareHandler:
        handler = self.secrets_handler.get_service(self.source, self.env_config)
        assert isinstance(handler, KhorosCareHandler)
        handler.logger = self.logger
        return handler

    @cached_property
    def s3_handler(self) -> AWSS3Handler:
        handler = self.secrets_handler.get_service(self.destination, self.env_config, mode="write")
        assert isinstance(handler, AWSS3Handler)
        return handler

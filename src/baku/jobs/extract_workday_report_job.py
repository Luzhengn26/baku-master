# Python Standard Library
import csv
import datetime as dt
from functools import cached_property
from io import StringIO
from uuid import uuid4

# Baku Dependencies
from baku import exceptions
from baku.handlers.api import SimpleHTTPHandler
from baku.handlers.catalog import CatalogHandler
from baku.handlers.storage import AWSS3Handler
from baku.jobs import JobInterface
from baku.utils import peek_iter


class ExtractWorkdayReportJob(JobInterface):
    type = "extract-workday-report-job"
    schema = {
        "$id": type,
        "properties": {
            "job_type": {"const": "ExtractWorkdayReportJob"},
            "depends_on": {"type": "array", "items": {"type": "string"}},
            "source": {
                "type": "object",
                "description": "Workday API source configuration",
                "properties": {
                    "type": {"type": "string", "description": "Type of data source (e.g., 'workday')"},
                    "service_name": {
                        "type": "string",
                        "description": "Service name referencing Workday API credentials in secrets configuration",
                    },
                },
                "required": ["service_name"],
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
                "required": ["service_name"],
            },
            "params": {
                "type": "object",
                "properties": {
                    "input": {
                        "type": "object",
                        "description": "Workday report extraction input parameters",
                        "properties": {
                            "report_path": {
                                "type": "string",
                                "description": "Path to the Workday custom report endpoint",
                            },
                            "delimiter": {
                                "type": "string",
                                "description": "Character used to separate fields in the input CSV from Workday",
                            },
                            "request_query_parameters": {
                                "type": "object",
                                "description": "Query parameters to pass to the Workday API request",
                            },
                        },
                        "required": ["report_path"],
                    },
                    "output": {
                        "type": "object",
                        "description": "Output file format configuration",
                        "properties": {
                            "encoding": {
                                "type": "string",
                                "enum": ["utf8"],
                                "description": "Character encoding for the output file",
                            },
                            "delimiter": {
                                "type": "string",
                                "description": "Character used to separate fields in CSV output",
                            },
                            "quotechar": {
                                "type": "string",
                                "description": "Character used to quote fields containing special characters",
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
                    },
                },
                "required": ["input", "output"],
            },
        },
        "required": ["job_type"],
    }

    """
    Example job:
    --------------
    source:
      type: workday
      service_name: workday_api
    destination:
      type: service
      service_name: baku_s3_api
    params:
      input:
        report_path: ccx/service/customreport2/jupiter/ISU_INT015_DW_NON_PI/INT015_DataWarehouse_JobProfiles_Custom_Report
        delimiter: ","
        request_query_parameters:
          format: csv
      output:
        encoding: utf-8
        delimiter: ","
        quotechar: '"'
        data_level: level_3
        compresssion: gzip
    """  # noqa B950

    def _parse_input(self) -> None:
        self.source = self.params["source"]["service_name"]
        self.destination = self.params["destination"]["service_name"]

        # input parameters
        self.input_params = self.params["params"]["input"]
        self.report_path = self.input_params["report_path"]
        self.request_query_parameters = self.input_params.get("request_query_parameters", {"format": "csv"})
        self.input_delimiter = self.input_params.get("delimiter", ",")

        # output params
        self.output_config = self.params["params"]["output"]
        self.output_encoding = self.output_config.get("encoding", "utf-8")
        self.output_delimiter = self.output_config.get("delimiter", ",")
        self.output_quotechar = self.output_config.get("quotechar", '"')
        self.output_compression = self.output_config.get("compression")
        self.data_level = self.output_config.get("data_level")

        self.output_compression = self.output_config.get("compression")
        if self.output_compression and not self.output_compression == "gzip":
            raise exceptions.InvalidArgumentError(f"Unknown compression {self.output_compression}")

    def _run(self):
        batch_id = str(uuid4())
        self.logger.info(f"Starting the data extraction for report: {self.report_path}, batch_id: {batch_id}")
        response = self.source_handler.get(path=self.report_path, query_params=self.request_query_parameters)

        if not response.text:
            self.logger.warning("No data was provided by the source, nothing to do")
            return

        self.logger.info(f"Extracted report: {self.report_path}, batch_id: {batch_id}")
        extension = "csv.gz" if self.output_compression else "csv"
        report_s3_filepath = (
            f"s3://{self.destination_handler.bucket_name}/{self.destination_handler.default_prefix}/"
            f"{self.pipeline_name}/{self.name}/"
            f"{self.data_level}/{dt.date.today().strftime('%Y-%m-%d')}/"
            f"{int(dt.datetime.now().timestamp())}.{extension}"
        )

        # Workday returns the data in the following format.
        #
        #  """
        #  Column_A,Column_B,Column_C\n
        #  row_1_a,row_1_b,row1_c\n
        #  row_2_a,row_2_b,row3_c\n
        #  """
        #
        # 1. the first row is the header
        # 2. each column is separated by ","
        # 3. the rows are separated by "\n"
        n_rows = self._write_file_to_s3(
            data_reader=csv.DictReader(StringIO(response.text), delimiter=self.input_delimiter),
            output_file_name=report_s3_filepath,
            batch_id=batch_id,
            encoding=self.output_encoding,
            delimiter=self.output_delimiter,
            quotechar=self.output_quotechar,
        )

        # Add entries to the Baku catalogs
        self.catalog_handler.write_catalog_entry(
            source_metadata={
                "catalog_type": "API",
                "url": f"{self.source_handler.host}/{self.report_path}",
                "query": self.request_query_parameters,
                "request_body": response.request.body,
                "response_body": None,
                "request_headers": response.request.headers,
                "response_headers": response.headers,
                "metadata": {"num_records": n_rows},
            },
            source_ids=None,
            destination_metadata={
                "catalog_type": "S3",
                "bucket": self.destination_handler.bucket_name,
                "file_path": report_s3_filepath,
                "data_level": self.data_level,
                "batch_id": batch_id,
                "metadata": {"num_records": n_rows},
            },
            check_pipeline_lock=False,
        )

    def _write_file_to_s3(
        self,
        data_reader: csv.DictReader,
        output_file_name: str,
        batch_id: str,
        quotechar: str = '"',
        delimiter: str = "\t",
        encoding: str = "utf-8",
        quoting=csv.QUOTE_MINIMAL,
    ) -> int:
        first_item, data_reader = peek_iter(iter(data_reader))
        fields = list(first_item.keys())
        fields.append("batch_id")

        num_records = 0
        with self.destination_handler.open(uri=output_file_name, mode="w", newline="", encoding=encoding) as f:
            csv_writer = csv.DictWriter(f, fieldnames=fields, quotechar=quotechar, quoting=quoting, delimiter=delimiter)
            csv_writer.writeheader()

            for record in data_reader:
                num_records += 1
                record["batch_id"] = batch_id

                csv_writer.writerow(record)
        return num_records

    @cached_property
    def destination_handler(self) -> AWSS3Handler:
        handler = self.secrets_handler.get_service(self.destination, self.env_config, mode="write")
        assert isinstance(handler, AWSS3Handler)
        return handler

    @cached_property
    def source_handler(self) -> SimpleHTTPHandler:
        handler = self.secrets_handler.get_service(self.source, self.env_config)
        assert isinstance(handler, SimpleHTTPHandler)
        handler.logger = self.logger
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

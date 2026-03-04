"""
Job that uses Zip Hq's APIs to download reports.

The job extracts data from the Zip API, iterates through responses which are paginated
by 100 records per page (hard limit by ZIP), and writes the data to a CSV file in a specified storage service.

@see: https://api.ziphq.com
"""

# Python Standard Library
import csv
import json
import time
import uuid
from collections.abc import Generator
from datetime import date

# Baku Dependencies
from baku.handlers.api import ZiphqHandler
from baku.handlers.catalog import CatalogHandler
from baku.handlers.storage import StorageHandlerInterface
from baku.handlers.storage.aws_s3_handler import AWSS3Handler
from baku.jobs import JobInterface


class ExtractZiphqJob(JobInterface):
    """Extract records from Zip Hq API."""

    type = "extract-ziphq-job"
    schema = {
        "$id": "extract-ziphq-job",
        "properties": {
            "job_type": {"const": "ExtractZiphqJob"},
            "depends_on": {"type": "array", "items": {"type": "string"}},
            "source": {
                "type": "object",
                "description": "Zip HQ API source configuration",
                "properties": {
                    "type": {
                        "type": "string",
                        "const": "service",
                        "description": "Type of data source (must be 'service')",
                    },
                    "service_name": {
                        "type": "string",
                        "const": "ziphq",
                        "description": "Service name for Zip HQ API (must be 'ziphq')",
                    },
                },
                "required": ["type", "service_name"],
            },
            "destination": {
                "type": "object",
                "description": "S3 destination configuration for extracted data",
                "properties": {
                    "type": {
                        "type": "string",
                        "const": "service",
                        "description": "Type of destination (must be 'service')",
                    },
                    "service_name": {
                        "type": "string",
                        "const": "baku_s3",
                        "description": "Service name for S3 bucket (must be 'baku_s3')",
                    },
                },
                "required": ["type", "service_name"],
            },
            "params": {
                "type": "object",
                "properties": {
                    "input": {
                        "type": "object",
                        "description": "Zip HQ API extraction input parameters",
                        "properties": {
                            "endpoint": {
                                "type": "string",
                                "description": "Zip HQ API endpoint to extract data from (e.g., 'approvals')",
                            },
                        },
                        "required": ["endpoint"],
                    },
                    "output": {
                        "type": "object",
                        "description": "Output file format configuration",
                        "properties": {
                            "format": {"const": "csv", "description": "Output file format (must be 'csv')"},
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
                            "encoding": {"type": "string", "description": "Character encoding for the output file"},
                            "compression": {
                                "type": "string",
                                "description": "Compression algorithm to apply to output file (e.g., 'gzip')",
                            },
                            "data_level": {
                                "type": "string",
                                "description": "Data sensitivity classification level (e.g., 'level_3', 'level_4')",
                            },
                        },
                        "required": ["format", "data_level", "quotechar", "header", "encoding"],
                    },
                },
                "required": ["input", "output"],
            },
        },
        "required": ["job_type", "depends_on", "source", "destination", "params"],
    }

    """
    S3 path: <bucket>/baku/<pipeline_name>/<job_name>/<data_level>/<survey_id>/<import_date>/<resource>.csv
    Example job:
    --------------
    source:
      type: service
      service_name: ziphq
    destination:
      type: service
      service_name: baku_s3
    params:
      input:
        endpoint: approvals
      output:
        format: csv
        compression: gzip
        delimiter: ","
        quotechar: '"'
        header: true
        encoding: utf8
        data_level: level_3
    """

    def _parse_input(self):
        """
        Parse the input parameters for the job and set up necessary attributes.
        This method extracts the source and destination service names, input parameters,
        and output configuration from the job parameters. It also generates a unique batch ID
        for the job run.
        """
        self.batch_id = str(uuid.uuid4())
        self.destination = self.params["destination"]["service_name"]
        self.source = self.params["source"]["service_name"]

        # input params
        self.input_params = self.params["params"]["input"]
        self.endpoint = self.input_params["endpoint"]

        # output params
        self.output_config = self.params["params"]["output"]
        self.delimiter = self.output_config.get("delimiter", ",")
        self.quotechar = self.output_config.get("quotechar", '"')
        self.header = self.output_config["header"]
        self.encoding = self.output_config["encoding"]
        self.compression = self.output_config.get("compression", "gzip").lower()
        self.data_level = self.output_config["data_level"]

    def _run(self):
        """
        Run the job to extract data from Zip Hq API and write it to S3.
        This method initializes the necessary handlers, fetches data from the Zip Hq API,
        and writes the data to a CSV file in S3. It also updates the catalog with the extraction details.
        """
        # Initialize Handlers.
        catalog_handler = self._get_catalog_handler()
        ziphq_handler = self._get_ziphq_handler()
        s3_handler = self._get_s3_handler()

        s3_path = self._get_s3_path(
            bucket_name=s3_handler.bucket_name,
            batch_id=self.batch_id,
            compression=self.compression,
        )

        self.logger.info(f"Extracting data from {self.endpoint} Zip Hq API endpoint.")

        start_time = time.time()
        record_count = self._write_to_s3(
            storage_handler=s3_handler,
            records=ziphq_handler.yield_records(self.endpoint),
            output_file_name=s3_path,
            header=self.header,
            csv_delimiter=self.delimiter,
            quotechar=self.quotechar,
            encoding=self.encoding,
        )
        elapsed_time = round(time.time() - start_time, 0)
        self.logger.info(
            f"Extracted {record_count} records from {self.endpoint} Zip Hq API endpoint in {elapsed_time} seconds."
        )

        self._write_to_catalog(
            catalog_handler=catalog_handler,
            s3_handler=s3_handler,
            s3_path=s3_path,
            url=f"{ziphq_handler.host}/{self.endpoint}",
            num_records=record_count,
            extraction_time=elapsed_time,
        )

        self.logger.info("Finished extracting from Zip Hq API and writing to S3")

    def _get_ziphq_handler(self) -> ZiphqHandler:
        """
        Get an instance of the Zip Hq API handler.
        Returns:
            ZiphqHandler: An instance of the Zip Hq API handler.
        """
        handler = self.secrets_handler.get_service(self.source, self.env_config)
        handler.logger = self.logger
        return handler

    def _get_s3_handler(self) -> AWSS3Handler:
        return self.secrets_handler.get_service(self.destination, self.env_config, mode="write")

    def _get_catalog_handler(self) -> CatalogHandler:
        """Build a wrapper around the default catalog handler."""
        catalog_handler = CatalogHandler(
            self.env_config,
            self.metadata_handler,
            self.pipeline_name,
            self.pipeline_id,
            self.pipeline_lock_key,
            self.name,
            self.id,
        )
        return catalog_handler

    def _write_to_s3(
        self,
        storage_handler: StorageHandlerInterface,
        records: Generator,
        output_file_name: str,
        header: bool,
        csv_delimiter: str,
        quotechar: str,
        encoding: str,
        quoting: int = csv.QUOTE_ALL,
    ):
        """
        Write the API response data to a CSV file in the specified storage service.
        Note: This method writes each record as a single JSON string into one
        CSV column named 'row_data'. This preserves the raw nested data structure
        and makes the extraction resilient to API schema changes.
        Args:
            storage_handler (StorageHandlerInterface): The storage handler to write the data.
            records (Generator): A generator that yields records from API response data.
            output_file_name (str): The name of the output file to write to.
            header (bool): Whether to write the header row in the CSV file.
            csv_delimiter (str): The delimiter to use in the CSV file.
            quotechar (str): The character used to quote fields in the CSV file.
            encoding (str): The encoding to use for the CSV file.
            quoting: Quoting style for the CSV writer.
        Returns:
            int: The number of records written to the CSV file.
        """
        with storage_handler.open(uri=output_file_name, mode="w", newline="", encoding=encoding) as fout:
            fields = ["row_data"]
            num_records = 0

            csv_writer = csv.DictWriter(
                fout, fieldnames=fields, delimiter=csv_delimiter, quotechar=quotechar, quoting=quoting
            )

            if header:
                csv_writer.writeheader()

            for chunk in records:
                if not chunk:
                    continue

                batch_to_write = [{"row_data": json.dumps(r)} for r in chunk]
                csv_writer.writerows(batch_to_write)
                num_records += len(chunk)
                self.logger.debug(f"Processed records so far: {num_records}")

        return num_records

    def _write_to_catalog(
        self,
        catalog_handler: CatalogHandler,
        s3_handler: StorageHandlerInterface,
        s3_path: str,
        url: str,
        **metadata: dict,
    ):
        """
        Write the catalog entry for the extracted data.
        Args:
            catalog_handler (CatalogHandler): The catalog handler to write the entry.
            s3_handler (StorageHandlerInterface): The S3 handler for writing the data.
            s3_path (str): The S3 path where the data is stored.
            url (str): The URL of the API endpoint used for extraction.
            metadata (dict): Additional metadata to include in the catalog entry.
        Returns:
            None
        """
        catalog_handler.write_catalog_entry(
            source_metadata={
                "catalog_type": "API",
                "url": url,
                "query": None,
                "request_body": None,
                "request_headers": None,
                "response_headers": None,
                "response_body": None,
                "metadata": metadata,
            },
            source_ids=None,
            destination_metadata={
                "catalog_type": "S3",
                "bucket": s3_handler.bucket_name,
                "file_path": s3_path,
                "data_level": self.data_level,
                "batch_id": self.batch_id,
                "metadata": metadata,
            },
            check_pipeline_lock=False,
        )

    def _get_s3_path(self, bucket_name: str, batch_id: str, compression: str):
        """
        Generate the S3 path for the output file based on the job parameters.
        Args:
            bucket_name (str): The name of the S3 bucket.
            batch_id (str): The unique identifier for the batch.
            compression (str): The type of compression to apply, e.g., "gzip".
        Returns:
            str: The S3 path for the output file.
        """
        compression_suffix = ".gz" if compression == "gzip" else ""
        today = date.today().strftime("%Y%m%d")

        return (
            f"s3://{bucket_name}/baku/api/"
            f"{self.pipeline_name}/{self.name}/"
            f"{self.data_level}/{today}/"
            f"ziphq_{today}_{batch_id}.csv{compression_suffix}"
        )

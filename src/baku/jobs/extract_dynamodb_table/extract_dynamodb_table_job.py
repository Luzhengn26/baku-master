# Python Standard Library
import json
from datetime import date
from functools import cached_property
from time import time
from uuid import uuid4

# Baku Dependencies
from baku import exceptions
from baku.handlers.catalog import CatalogHandler
from baku.jobs import JobInterface

from .writers import csv_writer


class ExtractDynamoDBTableJob(JobInterface):
    type = "extract-dynamodb-table-job"
    schema = {
        "$id": "extract-dynamodb-table-job",
        "properties": {
            "job_type": {"const": "ExtractDynamoDBTableJob"},
            "depends_on": {"type": "array", "items": {"type": "string"}},
            "source": {
                "type": "object",
                "description": "DynamoDB table source configuration",
                "properties": {
                    "type": {"const": "db", "description": "Type of data source (must be 'db')"},
                    "service_name": {
                        "type": "string",
                        "description": "Service name referencing DynamoDB table in secrets configuration",
                    },
                },
                "required": ["service_name"],
                "additionalProperties": False,
            },
            "destination": {
                "type": "object",
                "description": "S3 destination configuration for extracted data",
                "properties": {
                    "type": {"const": "service", "description": "Type of destination (must be 'service')"},
                    "service_name": {
                        "type": "string",
                        "description": "Service name referencing S3 bucket in secrets configuration",
                    },
                },
                "required": ["service_name"],
                "additionalProperties": False,
            },
            "params": {
                "type": "object",
                "properties": {
                    "input": {
                        "type": "object",
                        "description": "DynamoDB scan operation input parameters",
                        "properties": {
                            "data_level": {
                                "type": "string",
                                "enum": ["level_3", "level_4"],
                                "description": "Data sensitivity classification level",
                            },
                            "batch_size": {
                                "type": "number",
                                "description": "Maximum number of items to scan per batch",
                            },
                            "table_name": {"type": "string", "description": "Name of the DynamoDB table to scan"},
                            "exclusive_start_key": {
                                "type": "object",
                                "description": "Primary key of the item after which to start scanning (for pagination)",
                            },
                            "filter_expression": {
                                "type": "string",
                                "description": "Filter expression to apply to scanned items",
                            },
                            "segment": {
                                "type": "integer",
                                "description": "Segment number for parallel scans (0-indexed)",
                            },
                            "total_segments": {
                                "type": "integer",
                                "description": "Total number of segments for parallel scanning",
                            },
                            "expression_attribute_names": {
                                "type": "object",
                                "description": "Substitution tokens for attribute names in expressions",
                            },
                            "expression_attribute_values": {
                                "type": "object",
                                "description": "Substitution values for attributes in filter expressions",
                            },
                        },
                        "required": [
                            "data_level",
                            "batch_size",
                            "table_name",
                        ],
                        "additionalProperties": False,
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
                            "quoting": {
                                "type": "number",
                                "enum": [0, 1, 2],
                                "description": "CSV quoting style (0=QUOTE_MINIMAL, 1=QUOTE_ALL, 2=QUOTE_NONNUMERIC)",
                            },
                            "escapechar": {
                                "type": "string",
                                "description": "Character used to escape special characters",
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
                            "nullchar": {
                                "type": "string",
                                "description": "String representation for NULL values in output",
                            },
                            "partition_keys": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "List of attribute names to use for partitioning output files",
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
                "additionalProperties": False,
            },
        },
        "required": ["job_type", "depends_on", "source", "destination", "params"],
        "additionalProperties": False,
    }

    """
    S3 path: <bucket>/baku/rdbms/<pipeline_name>/<job_name>/<data_level>/
                    <source_latency:%Y_%m_%d>/<partition_keys>/<schema_id>/{batch_id}_{timestamp}.csv.gz
    """

    def _parse_input(self):
        self.source_name = self.params["source"]["service_name"]
        self.destination_name = self.params["destination"]["service_name"]

        self.input_params = self.params["params"]["input"]
        self.data_level = self.input_params["data_level"]
        self.batch_size = self.input_params["batch_size"]
        self.table_name = self.input_params["table_name"]
        self.exclusive_start_key = self.input_params.get("exclusive_start_key", {})
        self.filter_expression = self.input_params.get("filter_expression", "")
        self.expression_attribute_names = self.input_params.get("expression_attribute_names", {})
        self.expression_attribute_values = self.input_params.get("expression_attribute_values", {})
        self.segment = self.input_params.get("segment")
        self.total_segments = self.input_params.get("total_segments")

        self.output_config = self.params["params"]["output"]
        self.output_config.pop("format", None)  # Only csv so far.
        self.output_nullchar = self.output_config.pop("nullchar", "\\N")

        # Check if compression is valid.
        self.output_compression = self.output_config.get("compression")
        if self.output_compression and not self.output_compression == "gzip":
            raise exceptions.InvalidArgumentError(f"Unknown compression {self.output_compression}")

    def _run(self):
        batch_id = str(uuid4())
        start_key = self._get_fetch_start(self.catalog_handler)
        data, latest_evaluated_key = self.source_handler.scan(
            table_name=self.table_name,
            exclusive_start_key=start_key,
            limit=self.batch_size,
            filter_expression=self.filter_expression,
            expression_attribute_names=self.expression_attribute_names,
            expression_attribute_values=self.expression_attribute_values,
            segment=self.segment,
            total_segments=self.total_segments,
        )
        output_path = (
            f"s3://{self.destination_handler.bucket_name}/{self.destination_handler.default_prefix}/"
            f"rdbms/{self.pipeline_name}/{self.name}/"
            f"{self.data_level}/{date.today()}/"
        )

        try:
            query_start = time()
            output_files = csv_writer(
                storage_handler=self.destination_handler,
                data_reader=data,
                output_path=output_path,
                batch_id=batch_id,
                nullchar=self.output_nullchar,
                **self.output_config,
            )
            duration = time() - query_start
            num_records = sum([file_metadata["count"] for file, file_metadata in output_files.items()])

            self._update_event_info(fetched_records=num_records, duration=round(duration, 4))
            self.logger.info(
                f"""
                Wrote {num_records} records in {len(output_files)} files.
                LatestEvaluatedKey is {latest_evaluated_key or start_key}.
                Duration: {duration} seconds
            """
            )
        except Exception as err:
            raise exceptions.BakuError(f"Could not extract data from DynamoDB table {self.table_name}") from err

        # Write catalog entries
        if output_files:
            try:
                source_metadata = {
                    "catalog_type": "DynamoDB",
                    "table_name": str(self.table_name),
                    "latest_evaluated_key": json.dumps(latest_evaluated_key),
                    "metadata": {
                        "num_records": num_records,
                        "start_key": str(start_key),
                    },
                }
                destination_metadata = [
                    {
                        "catalog_type": "S3",
                        "bucket": self.destination_handler.bucket_name,
                        "file_path": file,
                        "data_level": self.data_level,
                        "batch_id": batch_id,
                        "metadata": {
                            "num_records": file_metadata["count"],
                            "size": file_metadata["size"],
                        },
                    }
                    for file, file_metadata in output_files.items()
                ]

                self.catalog_handler.write_catalog_entry_partitioned_output(
                    source_metadata=source_metadata,
                    destination_type="S3",
                    destination_metadata=destination_metadata,
                    check_pipeline_lock=True,
                )
            except Exception as err:
                raise exceptions.BakuError("Could not write catalog entries", err) from err

            self._update_event_info(confirmed_records=num_records)

    @cached_property
    def catalog_handler(self):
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
    def source_handler(self):
        return self.secrets_handler.get_service(self.source_name, self.env_config)

    @cached_property
    def destination_handler(self):
        return self.secrets_handler.get_service(self.destination_name, self.env_config)

    def _get_fetch_start(self, catalog_handler: CatalogHandler):
        """Returns the ending point of the last iteration or the default"""
        try:
            latest_key = catalog_handler.get_latest_evaluated_key()
            return latest_key if latest_key else self.exclusive_start_key
        except Exception as err:
            raise exceptions.BakuError("Could not get fetch start from catalog") from err

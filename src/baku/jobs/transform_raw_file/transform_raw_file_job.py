# Python Standard Library
import multiprocessing
import re
import traceback
import uuid
from functools import partial

# Baku Dependencies
from baku import state
from baku.exceptions import BakuError, InvalidArgumentError
from baku.handlers.catalog.catalog_handler import CatalogHandler
from baku.jobs import JobInterface

from .decoders.decode_adamantium_transaction_requests import decode as decode_adamantium_transaction_requests
from .decoders.decode_avro import decode as decode_avro
from .decoders.decode_csv import decode as decode_csv
from .decoders.decode_json import decode as decode_json
from .decoders.decode_protobuf import decode as decode_protobuf
from .decoders.decode_teleport_shared_services_events import decode as decode_teleport_shared_services_events
from .decoders.decode_visa_vss_text_file import decode as decode_vss115_report
from .readers.avro_raw_file_reader import read as read_avro_raw_file
from .readers.csv_raw_file_reader import read as read_csv_raw_file
from .readers.kafka_raw_file_reader import read as read_kafka_raw_file
from .readers.kinesis_raw_file_reader import read as read_kinesis_raw_file
from .readers.rdbms_raw_file_reader import read as read_rdbms_raw_file
from .readers.text_raw_file_reader import read as read_text_raw_file
from .transformers import transform
from .writers import csv_writer


class TransformRawFileJob(JobInterface):
    type = "transform-raw-file-job"
    schema = {
        "$id": "transform-raw-file-job",
        "properties": {
            "job_type": {
                "const": "TransformRawFileJob",
                "description": "Job type identifier, must be 'TransformRawFileJob'",
            },
            "depends_on": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of job names that must complete successfully before this job runs",
            },
            "source": {
                "description": "S3 source configuration for raw files to transform",
                "properties": {
                    "type": {
                        "type": "string",
                        "enum": ["service", "HTTPS"],
                        "description": "Type of source (service or HTTPS)",
                    },
                    "service_name": {
                        "type": "string",
                        "description": "Service name referencing S3 bucket in secrets configuration",
                    },
                },
                "required": ["type", "service_name"],
            },
            "destination": {
                "description": "S3 destination configuration for transformed files",
                "properties": {
                    "type": {"type": "string", "description": "Type of destination"},
                    "service_name": {
                        "type": "string",
                        "description": "Service name referencing S3 bucket in secrets configuration",
                    },
                },
                "required": ["type", "service_name"],
            },
            "params": {
                "type": "object",
                "properties": {
                    "source_pipeline_name": {
                        "type": ["array", "string"],
                        "description": "Name(s) of the source pipeline(s) to read files from",
                    },
                    "source_job_name": {
                        "type": ["array", "string"],
                        "description": "Name(s) of the source job(s) to read files from",
                    },
                    "source_file_filter": {
                        "type": "string",
                        "description": "Regular expression to filter files by their S3 path",
                    },
                    "max_file_age_days": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 36500,
                        "description": "Maximum age in days for files to process from catalog. Lower values improve query performance on large catalogs. Recommended: 7-30 days for daily pipelines, 60-90 for less frequent runs.",
                    },
                    "source_schema": {
                        "type": "string",
                        "description": "Source schema/format identifier (e.g., 'raw/v1')",
                    },
                    "destination_schema": {
                        "type": "string",
                        "description": "Destination schema/format identifier (e.g., 'csv/v1')",
                    },
                    "max_files_per_batch": {
                        "type": "integer",
                        "description": "Maximum number of source files to process per batch",
                    },
                    "max_records_per_batch": {
                        "type": "integer",
                        "description": "Maximum cumulative records to process per batch across all files",
                    },
                    "parallel_files": {"type": "integer", "description": "Number of files to process in parallel"},
                    "data_level": {
                        "type": "string",
                        "description": "Data sensitivity classification level (e.g., 'level_3', 'level_4')",
                    },
                    "input": {
                        "description": "Input file format and parsing configuration",
                        "properties": {
                            "source_type": {
                                "type": "string",
                                "enum": ["kinesis", "kafka", "rdbms", "csv", "avro", "text"],
                                "description": "Type of raw data source format",
                            },
                            "header": {
                                "type": "boolean",
                                "default": False,
                                "description": "Whether the input file contains a header row with column names",
                            },
                            "format": {
                                "type": "string",
                                "description": "Data format of the raw files (e.g., 'protobuf', 'json', 'csv', 'avro')",
                            },
                            "nullchar": {
                                "type": "string",
                                "description": "String representation for NULL values in input",
                            },
                            "quotechar": {
                                "type": "string",
                                "description": "Character used to quote fields containing special characters",
                            },
                            "quoting": {
                                "type": "integer",
                                "description": "CSV quoting style (0=QUOTE_MINIMAL, 1=QUOTE_ALL, 2=QUOTE_NONNUMERIC, 3=QUOTE_NONE)",
                            },
                            "escapechar": {
                                "type": "string",
                                "description": "Character used to escape special characters",
                            },
                            "delimiter": {
                                "type": "string",
                                "description": "Character used to separate fields in input",
                            },
                            "message": {"type": "string", "description": "Protobuf message type for protobuf format"},
                            "ignore_null_byte": {
                                "type": "boolean",
                                "description": "Whether to ignore null bytes in the input data",
                            },
                            "strict_schema": {
                                "type": "boolean",
                                "default": False,
                                "description": "Whether to enforce strict schema validation",
                            },
                            "compression": {
                                "type": "string",
                                "description": "Compression algorithm used for input files (e.g., 'gzip')",
                            },
                            "fields": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Ordered list of field names defining the input schema",
                            },
                        },
                        "required": [
                            "source_type",
                            "format",
                        ],
                        "if": {"properties": {"header": {"const": False}}},
                        "then": {
                            "properties": {"fields": {"type": "array", "items": {"type": "string"}}},
                            "required": ["fields"],
                        },
                    },
                    "output": {
                        "description": "Output file format configuration",
                        "properties": {
                            "format": {
                                "type": "string",
                                "enum": ["csv"],
                                "default": "csv",
                                "description": "Output file format (csv)",
                            },
                            "fields": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Ordered list of field names to include in output",
                            },
                            "filters": {
                                "type": "array",
                                "items": {"type": "object"},
                                "description": "List of filter conditions to apply to records",
                            },
                            "delimiter": {
                                "type": "string",
                                "description": "Character used to separate fields in CSV output",
                            },
                            "quotechar": {
                                "type": "string",
                                "description": "Character used to quote fields containing special characters",
                            },
                            "escapechar": {
                                "type": "string",
                                "description": "Character used to escape special characters",
                            },
                            "header": {
                                "type": "boolean",
                                "description": "Whether to include column names as the first row",
                            },
                            "encoding": {"type": "string", "description": "Character encoding for the output file"},
                            "compression": {
                                "type": "string",
                                "description": "Compression algorithm to apply to output file",
                            },
                            "nullchar": {
                                "type": "string",
                                "description": "String representation for NULL values in output",
                            },
                        },
                    },
                },
                "required": [
                    "source_pipeline_name",
                    "source_job_name",
                    "source_schema",
                    "destination_schema",
                    "data_level",
                    "input",
                    "output",
                ],
            },
        },
        "required": ["job_type", "depends_on", "source", "destination", "params"],
    }

    def _parse_input(self):
        """
        Example job

        convert-raw-http-logs-to-csv:
          job_type: TransformRawFileJob
          depends_on: []
          source:
            type: service
            service_name: baku_s3_streams
          destination:
            type: service
            service_name: baku_s3_streams
          params:
            source_pipeline_name: Baku_Local_Test_HTTP_Request_Extract -> lookup source pipeline
            source_job_name: extract-stream                            -> lookup source job
            source_file_filter: ""                                     -> Regex to filter files on s3_catalog.file_path
            max_file_age_days: 14                                      -> Maximum age in days for files to process from catalog
            source_schema: raw/v1                                      -> source raw format schema (no trailing '/')
            destination_schema: csv/v1                                 -> destination format schema e.g csv/v1 then csv/v2 etc  (no trailing '/')  # noqa: B950
            max_files_per_batch: 20                                    -> source job entries
            max_records_per_batch: 1000000                             -> optional limit records processed per batch
            parallel_files: 5                                          -> optional limit of files being processed in parallel
            data_level: level_3                                        -> data sensitivity level
            label: label
            input:
                source_type: kinesis
                header: false                                            -> Identify if the file has a header. 'input->fields' takes precedence over this parameter.  # noqa: B950
                format: protobuf
                nullchar: "\\N"
                compression: gzip                                        -> Specify if the raw file is compressed
                message: n26.proto.app.hassium.v1.customer_http_request_pb2.CustomerHttpRequest
                fields:                                                  -> Schema used to read the file
                - user_agent
                - user_ip
                - user_id
                - user_locale
                - device_token
                - method
                - path
                - time.seconds
                - time.nanos
            output:
                format: csv
                fields:
                - user_agent
                - user_ip
                - user_id
                - user_locale
                - device_token
                - method
                - path
                - time.seconds
                - time.nanos
                delimiter: "\t"
                quotechar: '"'
                header: false
                encoding: utf8
                compression: gzip
                nullchar: "\\N"

        """

        # get services from job config
        self.source_name = self.params["source"]["service_name"]
        self.destination_name = self.params["destination"]["service_name"]
        self.source_file_filter = self.params["params"].get("source_file_filter", None)
        # Default 30 days for normal operations. During pipeline versioning/backfills,
        # the automation generators will temporarily set this to 9999 to ensure all
        # historical data is captured while old and new versions run in parallel.
        self.max_file_age_days = self.params["params"].get("max_file_age_days", 30)

        self.source_pipeline_name = self.params["params"]["source_pipeline_name"]
        if isinstance(self.source_pipeline_name, str):
            self.source_pipeline_name = [self.source_pipeline_name]

        # read source job name and convert to tuple
        # source_job_name input can be string or list in the yaml
        self.source_job_name = self.params["params"]["source_job_name"]
        if isinstance(self.source_job_name, str):
            self.source_job_name = [
                self.source_job_name,
            ]
        self.source_schema = self.params["params"]["source_schema"]
        self.destination_schema = self.params["params"]["destination_schema"]

        self.data_level = self.params["params"]["data_level"]
        self.max_files_per_batch = self.params["params"].get("max_files_per_batch", 50)
        self.max_records_per_batch = self.params["params"].get("max_records_per_batch", 20000000)
        self.parallel_files = int(self.params["params"].get("parallel_files", 5))
        self.label = self.params["params"].get("label", None)

        self.input_config = self.params["params"]["input"]
        self.source_type = self.input_config["source_type"]
        self.input_format = self.input_config["format"]
        self.input_fields = self.input_config.get("fields", [])
        self.input_nullchar = self.input_config.pop("nullchar", "\\N")
        self.input_strict_schema = self.input_config.get("strict_schema", False)
        self.input_quotechar = self.input_config.get("quotechar", '"')
        # '"' is the default of the CSV module https://docs.python.org/3/library/csv.html#csv.Dialect.quotechar
        self.input_quoting = self.input_config.get("quoting", 0)
        # for quoting integer values for CSV module
        # csv.QUOTE_MINIMAL = 0 (default) https://docs.python.org/3/library/csv.html#csv.Dialect.quoting
        # csv.QUOTE_ALL = 1
        # csv.QUOTE_NONNUMERIC = 2
        # csv.QUOTE_NONE = 3
        self.source_header = self.input_config.pop("header", False)
        if self.input_fields and self.source_header:
            self.logger.warning(
                """
                Both input fields and source header are present in the job configuration.
                The input fields will take precendence over the header in the file and will be used as schema.
                """
            )

        self.output_config = self.params["params"].get("output", {})
        self.output_fields = self.output_config.pop("fields", self.input_fields)
        self.output_filters = self.output_config.pop("filters", [])
        self.output_nullchar = self.output_config.pop("nullchar", "\\N")
        self.output_format = self.output_config.pop("format", "csv")
        self.output_compression = self.output_config.get("compression")
        if self.output_compression and not self.output_compression == "gzip":
            raise InvalidArgumentError(f"Unknown compression {self.output_compression}")

        self.input_converter = self._get_input_converter(self.input_format)

    def _run(self):
        """Fetch the files to be processed from the catalog
        and parallelise the processing in batches established by the "parallel_files" limit.
        """
        catalog_handler = self._get_catalog_handler()
        files_to_process = self._get_files_to_process(catalog_handler, self.label)
        results_queue = multiprocessing.Queue()
        results = []
        metrics = []

        if len(files_to_process) == 0:
            self.logger.warning(f"Did not find any files to process: {files_to_process}")
        else:
            self.logger.info(
                f"Processing {len(files_to_process)} files with total records: "
                f"{max([file['cumulative_sum'] for file in files_to_process])}"
            )

        self._update_event_info(files_to_process=len(files_to_process))
        while any(files_to_process):
            batch_files = files_to_process[: self.parallel_files]
            del files_to_process[: self.parallel_files]

            sub_processes = []
            for file in batch_files:
                batch_id = file.get("batch_id") or str(uuid.uuid4())

                if self.parallel_files == 1:  # Just a way to easily disable multiprocessing calls.
                    results = [
                        self._process_file(file["file_path"], file["id"], batch_id, file["fetch_end"], self.logger)
                    ]
                else:
                    sub_processes += [
                        multiprocessing.Process(
                            target=self._process_file,
                            kwargs={
                                "file_path": file["file_path"],
                                "file_id": file["id"],
                                "batch_id": batch_id,
                                "fetch_end": file["fetch_end"],
                                "logger": self.logger,
                                "results_queue": results_queue,
                            },
                        )
                    ]

            [p.start() for p in sub_processes]
            [p.join() for p in sub_processes]

            while not results_queue.empty():
                results += [results_queue.get_nowait()]

            # If there are errors, log messages from subprocesses and raise an exception
            # in the main process.
            errors = [r for r in results if r["state"] == state.FAILED]
            if any(errors):
                for error in errors:
                    self.logger.exception(
                        f"""
                        Couldn't process file_id {error['file_id']}: \nfile_path: {error['file_path']} \n{' '.join(error["trace"])}
                    """.strip()
                    )
                raise BakuError(f"Pipeline failed to process files {[f['file_path'] for f in errors]}")

        total_records = sum([r.get("num_records", 0) for r in results])
        self._update_event_info(transformed_records=total_records)
        self.logger.info(
            f"All {len(files_to_process)} files processed successfully. Total processed records: {total_records}."
        )

        _metrics = [{**r["metrics"], **{"file_path": r["file_path"], "source_file_id": r["file_id"]}} for r in results]
        metrics += [_metrics]
        self._update_metrics(files=metrics)
        self._write_to_catalog(catalog_handler, results, self.label)

    def _get_files_to_process(self, catalog_handler, label: str | None = None) -> list:
        """Select the files to be processed and return a list of Dicts with named keys for each column."""
        files_to_process = catalog_handler.get_s3_files_to_process(
            source_pipeline_name=self.source_pipeline_name,
            source_job_name=self.source_job_name,
            label=label,
            max_files_per_batch=self.max_files_per_batch,
            max_records_per_batch=self.max_records_per_batch,
            source_file_filter=self.source_file_filter,
            max_file_age_days=self.max_file_age_days,
        )

        files = []
        for s3_file in files_to_process:
            path = s3_file[2] if "s3://" in s3_file[2] else f"s3://{s3_file[1]}/{s3_file[2]}"
            files += [
                {
                    "id": s3_file[0],
                    "bucket": s3_file[1],
                    "file_path": path,
                    "cumulative_sum": s3_file[3],
                    "fetch_end": s3_file[6],
                }
            ]

        return files

    def _get_input_converter(self, str_format):
        """Partially initialise functions with constants from this pipelines configuration.
        The idea is that we get a function that only needs a message passed to it.

        TODO: All decoders must return a flattened list of values to be written as CSV. We
            should change that to accept other output formats.
        """
        if str_format == "csv":
            return partial(
                decode_csv,
                delimiter=self.input_config["delimiter"],
                fields=self.input_fields,
                nullchar=self.input_nullchar,
                quotechar=self.input_quotechar,
                quoting=self.input_quoting,
                strict_schema=self.input_strict_schema,
            )

        if str_format == "json":
            return decode_json

        if str_format == "teleport_shared_services_events":
            return decode_teleport_shared_services_events

        if str_format == "protobuf":
            return partial(
                decode_protobuf,
                proto_message=self.input_config["message"],
                fields=self.input_fields,
                nullchar=self.input_nullchar,
            )

        if str_format == "adamantium_transaction_requests":
            return partial(
                decode_adamantium_transaction_requests,
                delimiter=self.input_config["delimiter"],
                fields=self.input_fields,
                nullchar=self.input_nullchar,
                quotechar=self.input_quotechar,
                quoting=self.input_quoting,
                output_fields=self.output_fields,
                strict_schema=self.input_strict_schema,
            )

        if str_format == "avro":
            return partial(decode_avro)

        # visa text files
        if str_format == "visa-vss-115":
            return partial(decode_vss115_report, fields=self.input_fields, nullchar=self.input_nullchar)

        raise InvalidArgumentError(f"Unknown format {str_format}")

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
        return self.secrets_handler.get_service(self.source_name, self.env_config)

    def _get_destination_handler(self):
        return self.secrets_handler.get_service(self.destination_name, self.env_config)

    def _get_reader(self, str_format, **kwargs):
        match self.source_type.lower():
            case "rdbms":
                if str_format == "csv":
                    reader = read_csv_raw_file
                else:
                    reader = read_rdbms_raw_file
            case "kinesis":
                reader = read_kinesis_raw_file
            case "kafka":
                reader = read_kafka_raw_file
            case "text":
                reader = read_text_raw_file
            case "csv":
                reader = read_csv_raw_file
            case "avro":
                reader = read_avro_raw_file
            case _:
                raise InvalidArgumentError(f"Unknown source_type. {self.source_type.lower()}")

        return reader(**kwargs)

    def _process_file(self, file_path: str, file_id: str, batch_id: str, fetch_end: str, logger, results_queue=None):
        try:
            logger.info(f"Processing input file: {file_path}")

            source_s3_handler = self._get_source_handler()
            destination_s3_handler = self._get_destination_handler()

            raw_data_reader = self._get_reader(
                str_format=self.input_format,
                file_uri=file_path,
                header=self.source_header,
                storage_handler=source_s3_handler,
                decoder=self.input_converter,
                nullchar=self.input_nullchar,
                batch_id=batch_id,
                logger=logger,
                **self.input_config,
            )

            # Define the output path with the same partitioning of the source path.
            output_path = file_path
            output_path = output_path.replace(self.source_schema, self.destination_schema)
            output_path = output_path.replace(source_s3_handler.bucket_name, destination_s3_handler.bucket_name)

            for source_pipeline in self.source_pipeline_name:
                output_path = re.sub(rf"(/)({source_pipeline})(/)", rf"\1{self.pipeline_name}\3", output_path)
            for source_job in self.source_job_name:
                output_path = re.sub(rf"(/)({source_job})(/)", rf"\1{self.name}\3", output_path)

            output_path = "/".join(output_path.split("/")[:-1])

            # Apply transformations
            transformed_data = transform(
                logger=self.logger,
                data_reader=raw_data_reader,
                filters=self.output_filters,
                fields=self.output_fields,
                ignore_null_byte=self.input_config.get("ignore_null_byte", False),
                nullchar=self.output_nullchar,
            )

            # Select writer type
            match self.output_format.lower():
                case "csv":
                    writer = csv_writer
                case _:
                    raise NotImplementedError(f"Unsupported output format provided: {self.output_format}")

            # Write to S3
            output_file, num_records, metrics = writer(
                storage_handler=destination_s3_handler,
                transformed_data=transformed_data,
                output_path=output_path,
                fields=self.output_fields,
                batch_id=batch_id,
                **self.output_config,
            )

            logger.info(f"Wrote file to S3 and catalog: {output_file}")
            results = {
                "file_id": file_id,
                "file_path": file_path,
                "batch_id": batch_id,
                "output_file": output_file,
                "num_records": num_records,
                "fetch_end": fetch_end,
                "state": state.SUCCESS,
                "metrics": metrics,
            }
        except Exception as ex:
            trace = traceback.format_exception(Exception, ex, ex.__traceback__)
            results = {
                "file_id": file_id,
                "file_path": file_path,
                "batch_id": batch_id,
                "state": state.FAILED,
                "exception": ex,
                "trace": trace,
            }

        if results_queue:
            results_queue.put_nowait(results)

        return results

    def _write_to_catalog(self, catalog_handler, files: list[dict] | None = None, label: str | None = None):
        """params:
        file - List of dictionaries with information about the files written in S3.
               Expected top level keys: [file_id, batch_id, output_file, num_records]
               Expected low level keys: [file_path, content_length]
        """
        if files is None:
            files = []
        self.logger.info(f"Writing {len(files)} entries to catalog.")

        destination_s3_handler = self._get_destination_handler()

        for file in files:
            metadata = {
                "format": self.output_format,
                "num_records": file["num_records"],
                "content_length": file.get("content_length"),
            }
            if file.get("fetch_end"):
                metadata["fetch_end"] = file["fetch_end"]

            catalog_handler.write_catalog_entry(
                source_metadata={"catalog_type": "S3"},
                source_ids=[file["file_id"]],
                destination_metadata={
                    "catalog_type": "S3",
                    "bucket": destination_s3_handler.bucket_name,
                    "data_level": self.data_level,
                    "batch_id": file["batch_id"],
                    "file_path": file["output_file"],
                    "metadata": metadata,
                },
                check_pipeline_lock=True,
                label=label,
            )

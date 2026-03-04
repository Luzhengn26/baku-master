# Python Standard Library
from datetime import datetime
from functools import cached_property
from os import getenv

# Third Party Dependencies
import pyarrow as pa
import pyarrow.csv as csv
import pyarrow.dataset as ds
import pyarrow.fs as fs
from pyarrow.csv import ISO8601

# Baku Dependencies
from baku import exceptions
from baku.handlers.catalog import CatalogHandler
from baku.handlers.iceberg import IcebergCatalogHandler
from baku.jobs import JobInterface
from baku.jobs.utils.iceberg_utils import convert_table_to_schema, modify_original_schema

DEFAULT_WRITE_MODE = "append"


class CopyFileToIcebergJob(JobInterface):
    """
    Copy files registered in the s3_catalog to a destination Iceberg table

    Example job:
    -----------
      import-to-postgres:
        job_type: CopyFileToIcebergJob
        depends_on: []
        source:
          type: service
          service_name: baku_s3
        destination:
          service_name: iceberg
        params:
          schema_name: public                       -> 1
          table_name: test_table                    -> 2
          source_pipeline_name: Some_Test_Pipeline  -> 3
          source_job_name: some-job                 -> 4
          max_records_per_batch: 200000             -> 5
          max_files_per_batch: 5                    -> 6
          write_mode: append                        -> 7
          input:                                    -> 8
            format: CSV
            delimiter: "\t"
            quotechar: '"'
            nullchar: "\\N"
            header: true
            encoding: UTF8
            timestamp_formatter: ["%Y-%m-%d %H:%M:%S"] -> 9
          output:                                      -> 10
            fields:
              - name: column1
    """

    # Helpers:
    # -------
    # 1&2 target schema and table for COPY command
    # 3 Lookup source pipeline
    # 4 Lookup source job(s)
    # 5 Optional limit records processed per batch (default is 20000000 here)
    # 6 Optional limit files processed per batch (default is 5 here)
    # 7 Write mode
    # 8 Input configuration
    # 9 Optional timestamp formatter for parsing non-ISO-8601 timestamps
    # 10 Optional output structure (can be used for column renaming or skipping)

    type = "iceberg-copy"
    schema = {
        "$id": "iceberg-copy",
        "properties": {
            "job_type": {
                "const": "CopyFileToIcebergJob",
                "description": "Job type identifier, must be 'CopyFileToIcebergJob'",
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
                "description": "Destination Iceberg catalog configuration",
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
                        "description": "Target Iceberg schema name, defaults to 'default'",
                    },
                    "table_name": {
                        "type": "string",
                        "description": "Target Iceberg table name",
                    },
                    "source_pipeline_name": {
                        "type": "string",
                        "description": "Name of the pipeline that created the source files",
                    },
                    "source_job_name": {
                        "type": "string",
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
                    "write_mode": {
                        "type": "string",
                        "enum": ["append", "overwrite"],
                        "default": DEFAULT_WRITE_MODE,
                        "description": "Write mode for Iceberg table: 'append' adds data, 'overwrite' replaces existing data",
                    },
                    "input": {
                        "type": "object",
                        "description": "Input file format configuration",
                        "properties": {
                            "format": {
                                "type": "string",
                                "enum": ["csv"],
                                "description": "Input file format, currently only 'csv' is supported",
                            },
                            "header": {
                                "type": "boolean",
                                "description": "Whether the CSV file has a header row, defaults to true",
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
                            "timestamp_formatter": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "List of timestamp format patterns for parsing non-ISO-8601 timestamps (e.g., '%Y-%m-%d %H:%M:%S')",
                            },
                            "fields": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "List of field names to read from the input file",
                            },
                        },
                        "required": [
                            "delimiter",
                            "format",
                        ],
                    },
                    "output": {
                        "type": "object",
                        "description": "Output configuration for column ordering and renaming",
                        "properties": {
                            "fields": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "List of output column names for reordering or renaming columns",
                            },
                        },
                    },
                },
                "required": [
                    "schema_name",
                    "table_name",
                    "source_pipeline_name",
                    "source_job_name",
                    "input",
                ],
            },
        },
        "required": ["job_type", "depends_on", "source", "destination", "params"],
    }

    # TODO update based on schema above
    def _parse_input(self):
        # get services from job config
        self.destination_service = self.params["destination"]["service_name"]
        self.source_pipeline_name = self.params["params"]["source_pipeline_name"]
        self.label = self.params["params"].get("label")

        # read source job name and convert to tuple
        # source_job_name input can be string or list in the yaml
        self.source_job_name = self.params["params"]["source_job_name"]
        if isinstance(self.source_job_name, str):
            self.source_job_name = [self.source_job_name]

        # default 20,000,000
        self.max_records_per_batch = self.params["params"].get("max_records_per_batch", 20000000)
        # default 5
        self.max_files_per_batch = self.params["params"].get("max_files_per_batch", 5)
        self.input_delimiter = self.params["params"]["input"].get("delimiter", "\t")
        self.input_header = self.params["params"]["input"].get("header", True)
        # Default 30 days for normal operations. During pipeline versioning/backfills,
        # the automation generators will temporarily set this to 9999 to ensure all
        # historical data is captured while old and new versions run in parallel.
        self.max_file_age_days = self.params["params"].get("max_file_age_days", 30)

        # Iceberg specific parameters
        self.write_mode = self.params["params"].get("write_mode", DEFAULT_WRITE_MODE)
        self.schema_name = self.params["params"].get("schema_name", "default")
        self.table_name = self.params["params"]["table_name"]
        self.output_config = self.params["params"].get("output")
        # read original column names (with None) or use provided in output config
        self.output_fields = self.output_config["fields"] if self.output_config else None
        self.rename_columns = self.output_config.get("rename_columns", False) if self.output_config else False
        self.use_custom_column_names = bool(self.rename_columns and self.output_fields)
        self.timestamp_formatter = self.params["params"]["input"].get("timestamp_formatter", [])
        if not self.input_header and self.use_custom_column_names is None:
            raise ValueError(
                "Invalid configuration: When 'header' is False, and both 'rename_columns' and 'output_fields' are not set,"
                "the first line will be skipped. Please set 'rename_columns' to True and provide 'output_fields' to define custom column names."
            )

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
    def _get_iceberg_handler(self) -> IcebergCatalogHandler:
        handler = self.secrets_handler.get_service(self.destination_service, self.env_config)
        assert isinstance(handler, IcebergCatalogHandler)
        return handler

    def _run(self):
        files_to_process = self.catalog_handler.get_s3_files_to_process(
            source_pipeline_name=self.source_pipeline_name,
            source_job_name=self.source_job_name,
            max_files_per_batch=self.max_files_per_batch,
            label=self.label,
            max_records_per_batch=self.max_records_per_batch,
            max_file_age_days=self.max_file_age_days,
        )

        self.logger.info(f"Files to process: {files_to_process}")

        num_records = max([f[3] for f in files_to_process] + [0])

        if len(files_to_process) == 0:
            self.logger.warning(f"Did not find any files to process: {files_to_process}")
            self.logger.info("Skipped COPY, no files found")
        else:
            self.logger.info(f"Processing {len(files_to_process)} files with total records: {num_records}")

            full_table_name = f"{self.schema_name}.{self.table_name}"

            table = self._get_iceberg_handler.catalog.load_table(full_table_name)

            # Read schema from existing Iceberg table
            table_schema: pa.Schema = table.schema().as_arrow()
            self.logger.info(f"Table has schema:\n{table_schema}")

            try:
                pyarrow_table: pa.Table = self._process_files(files_to_process, table_schema)
            except Exception as err:
                raise exceptions.BakuError(f"Could not process files: {err}") from err

            # Add new data to existing Iceberg table using mode specified in the pipeline
            # in a transaction to ensure atomicity
            with table.transaction() as destination_table:
                num_records = pyarrow_table.num_rows
                self.logger.info(f"Writing {num_records} records to Iceberg table: {self.table_name}")

                match self.write_mode:
                    case "append":
                        destination_table.append(pyarrow_table)
                    case "overwrite":
                        destination_table.overwrite(pyarrow_table)
                    case _:
                        raise ValueError(f"Invalid write mode: {self.write_mode}")

                self.logger.info(f"Successfully updated table with {num_records} records using mode: {self.write_mode}")

                # Write catalog entries for the processed files
                destination_metadata = {
                    "catalog_type": "Iceberg_Copy",
                    "destination_database": self.schema_name,
                    "destination_table": self.table_name,
                    "num_records_copied": num_records,
                }
                source_metadata = {"catalog_type": "S3"}
                source_ids = [file[0] for file in files_to_process]

                try:
                    self.catalog_handler.write_catalog_entry(
                        source_metadata=source_metadata,
                        source_ids=source_ids,
                        destination_metadata=destination_metadata,
                        check_pipeline_lock=True,
                        label="Iceberg",
                    )
                except Exception as err:
                    raise exceptions.BakuError(f"Could not write catalog entries: {err}") from err
                    # will roll back Iceberg transaction in case of any issues

    def _process_files(self, files: list[str], schema: pa.Schema) -> pa.Table:
        # Step 1: Modify the schema to expand timestamp columns to timestamp with timezone
        # exclude etl_updated to use schema for prevent pyarrow incorrect type auto-detection
        modified_schema = modify_original_schema(original_schema=schema)

        # Step 2: Define CSV format structure with appropriate options
        read_options = csv.ReadOptions(
            autogenerate_column_names=False,
            skip_rows=1 if self.input_header and self.use_custom_column_names else 0,
            # if None original column names are used, required with autogenerate_column_names=False
            column_names=self.output_fields if self.use_custom_column_names else None,
        )
        convert_options = csv.ConvertOptions(
            # column_types=modified_schema,
            strings_can_be_null=True,
            quoted_strings_can_be_null=True,
            # TODO maybe move to pipeline input params
            # Allows empty strings to be interpreted as nulls
            # Note! Input file usually contains multiple different null values
            null_values=["", "NULL", "NA", "\\N", "N/A", "nan", "NaN", "None"],
            timestamp_parsers=[ISO8601] + self.timestamp_formatter,
        )
        parse_options = csv.ParseOptions(delimiter=self.input_delimiter)
        csv_format = ds.CsvFileFormat(
            parse_options=parse_options,
            convert_options=convert_options,
            read_options=read_options,
        )

        # Step 3. Create Pyarrow filesystem object used to read files from S3
        # infers AWS credentials automatically, but needs to be initialized with endpoint URL for localstack
        filesystem = fs.S3FileSystem(anonymous=False, endpoint_override=getenv("AWS_S3_ADDR"))

        # Step 4: Read the files and combine them into a single PyArrow table
        tables = []
        for file in files:
            # Pyarrow expects S3 paths without the "s3://" prefix
            if "s3://" in file[2]:
                s3_location = file[2].replace("s3://", "")
            else:
                s3_location = f"{file[1]}/{file[2]}"

            self.logger.info(f"Processing file in S3: {s3_location}")

            dataset = ds.dataset(
                s3_location,
                format=csv_format,
                filesystem=filesystem,
                schema=modified_schema,  # provide schema to prevent pyarrow incorrect type auto-detection
            )

            # Warning! materialization of data into memory with to_table() method
            # Note! Required to be materialized in order to be passed into pyicberg write method

            # Step 4.1: Apply output config to the dataset
            try:
                if self.rename_columns:
                    self.logger.info("Renaming output columns based on provided output config")
                    raw_table: pa.Table = dataset.to_table().rename_columns(self.output_fields)
                elif self.output_fields:
                    self.logger.info("Re-ordering output columns based on provided output config")
                    raw_table: pa.Table = dataset.to_table().select(self.output_fields)
                else:
                    raw_table: pa.Table = dataset.to_table()
            except Exception as err:
                raise exceptions.BakuError(
                    f"Cannot create pyarrow table."
                    f"Dataset schema: {modified_schema}."
                    f"Output fields: {self.output_fields}.\n"
                    f"Error: {err}"
                ) from err

            # Step 4.2: Populate etl_updated default value for the whole table
            num_records = raw_table.num_rows
            current_timestamp = datetime.now()
            etl_updated_column = pa.array([current_timestamp] * num_records, type=pa.timestamp("us"))

            # add column, as input files do not have this column
            raw_table = raw_table.append_column("etl_updated", etl_updated_column)

            # Step 4.3: Convert back to original schema (compatible with provided Iceberg schema)
            raw_table = convert_table_to_schema(raw_table, schema)
            tables.append(raw_table)

        # Step 4: Concatenate all files into one PyArrow table
        # TODO(1) maybe do not combine and write file by file
        # TODO(2) maybe use dataset.scanner() to materialize in chunks
        #  (writing into pyiceberg as a transaction requires materialized table)
        combined_table = pa.concat_tables(tables, promote_options="none")  # raise exception if schemas do not match
        return combined_table

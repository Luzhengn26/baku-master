# Python Standard Library
import csv
import itertools
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

# Third Party Dependencies
from dateutil import parser

# Baku Dependencies
from baku.exceptions import BakuError, NoQualifyingRecordsFound
from baku.handlers.catalog import CatalogHandler
from baku.jobs import JobInterface
from baku.utils import retry


class ExtractSalesforceTableJob(JobInterface):
    """Job that fetches data, and exports this data into Salesforce.

    The data acquisition behavior is implemented now via a query to a database, but may be
    changed in the future.

    The class name must match with job_type in the yaml file.

    Code owner: Jirka Hubacek
    """

    type = "extract-salesforce-table-job"
    schema = {
        "$id": "extract-salesforce-table-job",
        "type": "object",
        "properties": {
            "job_type": {"const": "ExtractSalesforceTableJob"},
            "depends_on": {"type": "array", "items": {"type": "string"}},
            "source": {
                "type": "object",
                "description": "Salesforce API source configuration",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "const": "salesforce_v2",
                        "description": "Service name for Salesforce API (must be 'salesforce_v2')",
                    },
                    "type": {
                        "type": "string",
                        "const": "service",
                        "description": "Type of data source (must be 'service')",
                    },
                },
                "required": ["service_name", "type"],
            },
            "destination": {
                "type": "object",
                "description": "S3 destination configuration for extracted data",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "const": "baku_s3",
                        "description": "Service name for S3 bucket (must be 'baku_s3')",
                    },
                    "type": {
                        "type": "string",
                        "const": "service",
                        "description": "Type of destination (must be 'service')",
                    },
                },
                "required": ["service_name", "type"],
            },
            "params": {
                "type": "object",
                "properties": {
                    "input": {
                        "type": "object",
                        "description": "Salesforce object extraction input parameters",
                        "properties": {
                            "source_table_name": {
                                "type": "string",
                                "description": "Name of the Salesforce object to extract (e.g., 'Account', 'Contact')",
                            },
                            "source_columns": {
                                "type": "array",
                                "description": "List of field names to extract; if omitted, extracts all fields",
                            },
                            "batch_size": {
                                "type": "integer",
                                "description": "Maximum number of records to extract per batch",
                            },
                            "fetch_column": {
                                "type": "string",
                                "description": "Field name used for incremental extraction (typically 'LastModifiedDate')",
                            },
                            "source_latency_interval_seconds": {
                                "type": "integer",
                                "description": "Number of seconds to subtract from current time to avoid extracting very recent data",
                            },
                            "default_fetch_start": {
                                "type": "string",
                                "description": "Default starting timestamp for fetch_column when no previous extraction exists",
                            },
                        },
                        "required": ["source_table_name", "fetch_column"],
                    },
                    "output": {
                        "type": "object",
                        "description": "Output file format configuration",
                        "properties": {
                            "format": {"type": "string", "description": "Output file format (e.g., 'csv')"},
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
                                "description": "Compression algorithm to apply to output file",
                            },
                            "data_level": {
                                "type": "string",
                                "description": "Data sensitivity classification level (e.g., 'level_3', 'level_4')",
                            },
                        },
                        "required": ["data_level"],
                    },
                },
                "required": ["input", "output"],
            },
        },
        "required": ["job_type", "depends_on", "source", "destination", "params"],
    }

    def _parse_input(self):
        """Parse parameters specified in the pipeline configuration"""

        self.source_service = self.params["source"]["service_name"]
        self.baku_s3 = self.params["destination"]["service_name"]

        # input params
        self.input_params = self.params["params"]["input"]
        self.source_table_name = self.input_params["source_table_name"]

        # extract job approach
        self.source_columns = self.input_params.get("source_columns", None)
        self.pack_columns_into_json = self.select_all_columns = False
        if not self.source_columns:
            self.pack_columns_into_json = self.select_all_columns = True

        self.fetch_column = self.input_params["fetch_column"]
        # Include fetch column automatically if it's not already specified
        if self.source_columns is not None and self.fetch_column not in self.source_columns:
            self.source_columns.append(self.fetch_column)
        self.batch_size = self.input_params.get("batch_size", 100000)
        self.default_fetch_start = parser.parse(
            self.input_params.get("default_fetch_start", "2000-01-01T00:00:00+00:00")
        )
        self.source_latency = self.input_params.get("source_latency_interval_seconds", 600)

        # output params
        self.output_params = self.params["params"]["output"]
        self.format = self.output_params.get("format", "csv")
        self.delimiter = self.output_params.get("delimiter", "\t")
        self.quotechar = self.output_params.get("quotechar", '"')
        self.header = self.output_params.get("header", False)
        self.encoding = self.output_params.get("encoding", "utf8")
        self.compression = self.output_params.get("compression", "gzip")
        self.data_level = self.output_params["data_level"]

    def _retrieve_data_from_sf(self, catalog_handler, sf_handler):
        """
        Getting data from SF comprises of two steps:
            - Determine extraction window
            - Extract data

        Parameters:
            - catalog_handler (CatalogHandler): Catalog handler
            - sf_handler (SalesForceHandler): Salesforce handler

        Returns:
            - fetch_start (datetime): Lower bound time-zone aware for extraction window.
            - fetch_end (datetime): Upper bound time-zone aware for extraction window.
            - extracted_data (list[dict[string,string]]): Extracted data from Salesforce
        """
        self.logger.info("Retrieving data from Salesforce.")
        try:
            fetch_start, fetch_end = self.get_extraction_window(
                catalog_handler, self.source_table_name, self.default_fetch_start, self.source_latency
            )
            self.logger.info(f"Extraction window (inclusive, exclusive): {fetch_start} - {fetch_end}")

            # Extract data from Salesforce
            extracted_data = sf_handler.extract_data(
                self.source_columns,
                self.source_table_name,
                self.fetch_column,
                fetch_start,
                fetch_end,
                self.batch_size,
            )

            self.logger.info(f"Retrieved {len(extracted_data)} records from Salesforce.")
            return fetch_start, fetch_end, extracted_data

        except Exception as err:
            raise BakuError("Could not retrieve data from Salesforce", err) from err

    def _setup_handlers(self):
        """
        Setups handlers for:
            - Baku Catalog
            - Sales Force
            - S3

        Returns:
            catalog_handler (CatalogHandler): Catalog handler
            sf_handler (SalesForceHandler): Salesforce handler
            s3_handler (AWSS3Handler): S3 handler)
        """
        self.logger.info("Setting up handlers.")
        try:
            catalog_handler = CatalogHandler(
                self.env_config,
                self.metadata_handler,
                self.pipeline_name,
                self.pipeline_id,
                self.pipeline_lock_key,
                self.name,
                self.id,
            )

            sf_handler = self.secrets_handler.get_service(self.source_service, self.env_config)
            s3_handler = self.secrets_handler.get_service(self.baku_s3, self.env_config, mode="write")

            return catalog_handler, sf_handler, s3_handler

        except Exception as err:
            raise BakuError("Could not setup handlers.", err) from err

    @retry()
    def _run(self) -> None:
        """
        The job's controlling method. Fetch data from Salesforce, drops them into S3 bucket and writes catalog entries

        Returns:
            None
        """
        batch_id = uuid4()

        catalog_handler, sf_handler, s3_handler = self._setup_handlers()

        if self.select_all_columns:
            self.source_columns = sf_handler.probe_table_columns(self.source_table_name)

        fetch_start, fetch_end, extracted_data = self._retrieve_data_from_sf(catalog_handler, sf_handler)
        data, fetch_end = self._adjust_extraction_window(extracted_data, fetch_end)

        uri, record_count = self._store_data_to_s3(s3_handler, fetch_start, batch_id, data, self.pack_columns_into_json)

        self._write_to_catalog(
            catalog_handler,
            s3_handler,
            fetch_start,
            fetch_end,
            uri,
            batch_id,
            record_count,
        )

        self._update_event_info(confirmed_records=record_count)

    def _adjust_extraction_window(self, extracted_data, fetch_end):
        """
        If the maximal batch size has been met, eliminate the most recent record as its last modified date
        is going to be used as the lower boundary for the upcoming batch.

        If the batch size has not been met, no action is requred as we keep the already set fetch_end

        Parameters:
            - extracted_data (list[dict[string,string]]): Extracted data from Salesforce
            - fetch_end (datetime): Upper bound time-zone aware for extraction window.
        Returns:
            - data (list[tuple]): If needed, adjusted extracted data from Salesforce
            - fetch_end (datetime): If needed, adjusted upper bound time-zone aware for extraction window.
        """
        if len(extracted_data) == self.batch_size:
            data, fetch_end = self._discard_latest_records(extracted_data, self.fetch_column, self.source_columns)
            return data, fetch_end

        return extracted_data, fetch_end

    def _discard_latest_records(self, extracted_data, fetch_column, source_columns):
        """
        Threads through extracted data and discards the most recent records defined by fetch_column

        Parameters:
            extracted_data (list[tuple]): Extracted data from Salesforce
            fetch_column (string): Fetch Column
            source_columns (string): List of columns used for projection

        Returns:
            filtered_data (list[dict[string,string]]): Extracted data from Salesforce less of the most recent record
            recent_modified_date (datetime): Timestamp of the most recent record in the extracted_data parameter
        """
        self.logger.info(
            "Maximum batch size has been reached. Since extraction operates with open;closed intervals, "
            "dropping the most recent record to ensure the next"
            + "batch won't miss the other records of potentionally the same last modified timestamp."
        )

        if not extracted_data:
            raise BakuError("Provided extracted_data is empty")

        fetch_column_index = source_columns.index(fetch_column)

        # We retrive records in the ascending order, so we pick the last record to get the most recent modified date
        recent_modified_date = parser.parse(extracted_data[-1][fetch_column_index])

        # Iterate backwards and kepp removing records before we hit a timestamp
        # that is less than the most recent one

        filtered_data = list(
            filter(lambda d: parser.parse(d[fetch_column_index]) < recent_modified_date, extracted_data)
        )

        self.logger.info(f"Removed {len(extracted_data) - len(filtered_data)} record from the batch")

        if len(filtered_data) == 0:
            raise NoQualifyingRecordsFound(
                f"All records have the same value for {fetch_column}. Can’t ensure batch boundaries. "
                "Try increasing the batch size parameter or inspect the source data "
                "for a way too many records recently"
            )

        return filtered_data, recent_modified_date

    def get_extraction_window(
        self, catalog_handler, source_table_name, default_fetch_start, source_latency_interval_seconds
    ):
        """
        Determine exteraction window based on the catalog entry.
        If the entry doesn't exist, go with the default value.
        Caps fetch_end on 1 year from fetch_start to narrow extraction window so the query wouldn't timeout in Salesforce.

        Parameters:
            - catalog_handler (CatalogHandler): Database handler to the Baku catalog
            - source_table_name (str): Salesforce table for data extraction
            - default_fetch_start (str): Fetch start specified in the
                pipeline yaml file configuration in YYYY-MM-DDT00:00:00Z format
            - source_latency_interval_seconds (int): Ignore records newer between now and the parameter.
                Specified in the pipeline yaml file configuration.

        Returns:
            - fetch_start (datetime): Lower bound time-zone aware for extraction window.
            - fetch_end (datetime): Upper bound time-zone aware for extraction window.
        """
        fetch_start = catalog_handler.read_last_fetch_end_value(
            schema_name="NA",
            table_name=source_table_name,
            fetch_type="timestamptz",
            default_value=f"'{default_fetch_start}'",
        )[0]

        fetch_end = min(
            fetch_start + timedelta(days=365),
            datetime.now(UTC) - timedelta(seconds=source_latency_interval_seconds),
        )

        return fetch_start, fetch_end

    def _store_data_to_s3(self, s3_handler, fetch_start, batch_id, data, pack_columns_into_json):
        """
        The method comprises of the following steps:
            - Get the target file's uri
            - Store the extrated data to S3

        Parameters:
            - s3_handler (AWSS3Handler): S3 Handler
            - fetch_start (datetime): Lower bound extraction window
            - batch_id (uuid): Batch id
            - data (list[dict[string,string]]): Extracted data from Salesforce to be stored

        Returns:
            - uri (string): File's uri
            - record_count (int): Record stored to S3 count

        """
        try:
            uri = self.get_csv_file_path(
                s3_handler.bucket_name,
                s3_handler.default_prefix,
                self.pipeline_name,
                self.name,
                self.data_level,
                self.source_table_name,
                fetch_start,
                batch_id,
                self.compression,
            )

            self.logger.info(f"Storing data to S3: {uri}")

            if pack_columns_into_json:
                record_count = self.write_csv_pack_columns_into_json(
                    batch_id,
                    self.source_columns,
                    data,
                    s3_handler,
                    uri,
                    self.encoding,
                    self.header,
                    self.delimiter,
                    self.quotechar,
                )

            else:
                record_count = self.write_csv_columnar_structure(
                    batch_id,
                    self.source_columns,
                    data,
                    s3_handler,
                    uri,
                    self.encoding,
                    self.header,
                    self.delimiter,
                    self.quotechar,
                )

            self.logger.info(f"Wrote {record_count} rows")
            return uri, record_count

        except Exception as exc:
            raise BakuError("Could not store data to S3.") from exc

    def _write_to_catalog(self, catalog_handler, s3_handler, fetch_start, fetch_end, uri, batch_id, record_count):
        """
        Prepares metadata for catalog and attempts to store them.

        Parameters:
            - catalog_handler (CatalogHandler): Database handler to the Baku catalog
            - s3_handler (AWSS3Handler): S3 Handler
            - fetch_start (datetime): Lower bound extraction window
            - fetch_end (datetime): Upper bound time-zone aware for extraction window.
            - uri (string): File's uri
            - batch_id (uuid): Batch id
            - record_count (int): Record stored to S3 count

        Returns:
            None
        """

        self.logger.info("Writing catalog entries")
        salesforce_metadata = {
            "catalog_type": "RDBMS",
            "schema_name": "NA",
            "table_name": self.source_table_name,
            "fetch_start": str(fetch_start),
            "fetch_end": str(fetch_end),
            "fetch_type": "datetime",
            "num_records": record_count,
            "metadata": {"db_type": "Salesforce"},
            "source_latency": str(self.source_latency),
        }

        s3_metadata = {
            "catalog_type": "S3",
            "bucket": s3_handler.bucket_name,
            "file_path": uri,
            "data_level": self.data_level,
            "batch_id": batch_id,
            "metadata": {
                "num_records": record_count,
                "fetch_start": str(fetch_start),
                "fetch_end": str(fetch_end),
            },
        }

        try:
            catalog_handler.write_catalog_entry(
                source_metadata=salesforce_metadata,
                source_ids=None,
                destination_metadata=s3_metadata,
                check_pipeline_lock=False,
            )

        except Exception as err:
            raise BakuError("Could not write catalog entries", err) from err

    def write_csv_columnar_structure(
        self, batch_id, source_columns, extracted_data, s3_handler, uri, encoding, header, csv_delimiter, quotechar
    ) -> int:
        """
        Writes csv to S3
        column_1 | column_2 | column_3
        a        | b        | b
        Parameters:
            - batch_id (int): Batch id
            - source_columns (list[string]): Column names extracted from the source table
            - extracted_data (list[typle(string)]): Data to write
            - s3_handler (AWSS3Handler): S3 Handler
            - uri (string): File's uri
            - encoding (string): FIle encoding
            - header (Bool): Write header to the file?

        Returns:
            - num_records (int): Record count written to S3
        """

        # Determine attributes based on the first record's dictionary structure,
        source_columns.append("batch_id")

        with s3_handler.open(uri, mode="w", newline="", encoding=encoding) as csvfile:
            writer = csv.writer(
                csvfile,
                delimiter=csv_delimiter,
                quotechar=quotechar,
                quoting=csv.QUOTE_MINIMAL,
            )

            writer.writerow(source_columns) if header else None

            num_records = 0
            for record in extracted_data:
                record = itertools.chain(record, [batch_id])
                # To get rid of any non-UTF characters we encode all string type attributes to UTF-8. The namereplace
                # parameter ensures all non-UTF-8 characters get persisted with a prefixed with double backslash.
                row = [
                    x.encode(encoding="UTF-8", errors="namereplace").decode() if isinstance(x, str) else x
                    for x in record
                ]
                writer.writerow(row)
                num_records += 1

        return num_records

    def write_csv_pack_columns_into_json(
        self, batch_id, source_columns, extracted_data, s3_handler, uri, encoding, header, csv_delimiter, quotechar
    ) -> int:
        """
        Writes csv to S3 with row_data in a json-like structure
        row_data    | batch_id
        {source_column_a: content_a, source_column_b: content_b }| uuid4()

        Parameters:
            - batch_id (int): Batch id
            - source_columns (list[string]): Column names extracted from the source table
            - extracted_data (list[typle(string)]): Data to write
            - s3_handler (AWSS3Handler): S3 Handler
            - uri (string): File's uri
            - encoding (string): FIle encoding
            - header (Bool): Write header to the file?

        Returns:
            - num_records (int): Record count written to S3
        """
        csv_file_columns = ["row_data", "batch_id"]
        with s3_handler.open(uri, mode="w", newline="", encoding=encoding) as csvfile:
            writer = csv.DictWriter(
                csvfile,
                delimiter=csv_delimiter,
                fieldnames=csv_file_columns,
                quotechar=quotechar,
            )

            writer.writeheader() if header else None

            num_records = 0
            for extracted_row in extracted_data:
                # To get rid of any non-UTF characters we encode all string type attributes to UTF-8. The namereplace
                # parameter ensures all non-UTF-8 characters get persisted with a prefixed with double backslash.
                encoded_row = [
                    x.encode(encoding="UTF-8", errors="namereplace").decode() if isinstance(x, str) else x
                    for x in extracted_row
                ]
                row = self._pack_columns_into_json(source_columns, encoded_row)
                row["batch_id"] = batch_id
                writer.writerow(row)
                num_records += 1

        return num_records

    def _pack_columns_into_json(self, source_columns, row) -> dict:
        """
        Dumps into a dictionary a json with keys the source columns, and as values their content

        Example
            Input:
                source_columns = ["source_column_a", "source_column_b"]
                row = ["content_a", "content_b"]
            Output:
                {source_column_a: content_a, source_column_b: content_b }

        Parameters:
            - source_columns (list[string]): Column names extracted from the source table
            - row (list[string]): Data to write

        Returns:
            - packed_columns_into_json (dict): Dictionary containing the columns and their content
        """
        return {"row_data": json.dumps(dict(zip(source_columns, row, strict=True)))}

    def get_csv_file_path(
        self,
        s3_handler_bucket_name,
        s3_handler_default_prefix,
        pipeline_name,
        name,
        data_level,
        source_table_name,
        fetch_start,
        batch_id,
        compression,
    ):
        """
        Build S3 uri for the extracted data.
        Parameters:
            - s3_handler_bucket_name (string): Bucket name
            - s3_handler_default_prefix (string): Base folder in the bucket
            - pipeline_name (string): Pipeline name
            - name (string): Job name
            - data_level (string): Data level
            - source_table_name (string): Source Salesforce object
            - fetch_start (datetime): Lower bound extraction window
            - batch_id (uuid): Batch id
            - compression (string): Compression method

        Returns:
            uri (string): Computed URI for extracted data
        """
        csv_name_fetch_start_str = f"{fetch_start:%Y_%m_%d_%H_%M_%S}"

        csv_file_path = (
            f"{s3_handler_default_prefix}/salesforce/{pipeline_name}/{name}/"
            f"{data_level}/"
            f"{source_table_name}_{csv_name_fetch_start_str}_{batch_id}.csv"
        )

        # aws_s3_handler infers compression based on the extension
        if compression == "gzip":
            csv_file_path += ".gz"

        uri = f"s3://{s3_handler_bucket_name}/{csv_file_path}"
        return uri

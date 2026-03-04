"""
Upload data from the Postgres or Redshift DWH in CSV format to an SFTP location

The job will run a query in the source database and write the result to a new file in the destination storage location.
"""

# Python Standard Library
import csv
import json
import os
import uuid
from collections.abc import Generator
from datetime import UTC, datetime

# Third Party Dependencies
import psycopg2
from jinja2 import Template

# Baku Dependencies
from baku import exceptions
from baku.handlers.catalog import CatalogHandler
from baku.handlers.secrets import GPGHandler
from baku.handlers.storage import StorageHandlerInterface
from baku.jobs import JobInterface
from baku.state import BakuState
from baku.utils import retry
from baku.utils.utils import peek_iter, read_template_file


class RedshiftToFileExportJob(JobInterface):
    type = "redshift-to-file-export-job"

    schema = {
        "$id": "redshift-to-file-export-job",
        "properties": {
            "job_type": {"const": "RedshiftToFileExportJob"},
            "depends_on": {"type": "array", "items": {"type": "string"}},
            "source": {
                "type": "object",
                "description": "Redshift or PostgreSQL database source configuration",
                "properties": {
                    "type": {"type": "string", "description": "Type of data source (e.g., 'service')"},
                    "service_name": {
                        "type": "string",
                        "description": "Service name referencing database in secrets configuration",
                    },
                    "labels": {
                        "type": "object",
                        "default": {},
                        "description": "Additional labels to apply to database connections",
                    },
                },
            },
            "destination": {
                "type": "object",
                "description": "SFTP or storage destination configuration for exported files",
                "properties": {
                    "type": {"type": "string", "description": "Type of destination (e.g., 'service')"},
                    "service_name": {
                        "type": "string",
                        "description": "Service name referencing destination in secrets configuration",
                    },
                },
            },
            "archive": {
                "type": "object",
                "description": "S3 archive configuration for storing exported files before encryption/transfer",
                "properties": {
                    "type": {"type": "string", "description": "Type of archive storage (e.g., 'service')"},
                    "service_name": {
                        "type": "string",
                        "description": "Service name referencing S3 bucket in secrets configuration",
                    },
                },
            },
            "params": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "object",
                        "description": "SQL query configuration",
                        "properties": {
                            "template": {
                                "type": "string",
                                "format": "jinja2-file",
                                "validators": ["template-path-validator"],
                                "description": "Path to Jinja2 SQL template file relative to pipeline directory",
                            },
                        },
                    },
                    "data_level": {
                        "type": "string",
                        "description": "Data sensitivity classification level (e.g., 'level_3', 'level_4')",
                    },
                    "upload_path": {
                        "type": "string",
                        "description": "Destination file path with support for strftime formatting (e.g., 'data/export_%Y_%m_%d.csv')",
                    },
                    "on_conflict": {
                        "type": "string",
                        "description": "Action to take if destination file already exists (e.g., 'keep', 'overwrite')",
                    },
                    "gpg_encrypt": {
                        "type": "object",
                        "description": "GPG encryption configuration for the exported file",
                        "properties": {
                            "key_source": {
                                "type": "string",
                                "description": "Source of the GPG public key ('file', 'http', or 'text')",
                            },
                            "path": {
                                "type": "string",
                                "description": "Path to GPG public key file (when key_source is 'file')",
                            },
                            "trust": {
                                "type": "boolean",
                                "description": "Whether to trust the GPG key without verification",
                            },
                        },
                    },
                    "format": {
                        "type": "object",
                        "description": "Output file format configuration",
                        "properties": {
                            "type": {"type": "string", "enum": ["CSV", "JSON"], "description": "Output file format"},
                            "delimiter": {
                                "type": "string",
                                "default": ",",
                                "description": "Character used to separate fields in CSV output",
                            },
                            "quotechar": {
                                "type": "string",
                                "default": '"',
                                "description": "Character used to quote fields containing special characters",
                            },
                        },
                        "required": ["type"],
                    },
                },
                "required": ["query", "data_level", "upload_path"],
                "additionalProperties": False,
            },
        },
        "required": ["job_type", "source", "destination", "archive", "params", "depends_on"],
        "additionalProperties": False,
    }

    """
    Example job:
    --------------

    job_type: RedshiftToFileExportJob
    source:
        type: service
        service_name: redshift_dwh
        labels:
            team: dwh
    destination:
        type: service
        service_name: external_sftp
    archive:
        type: service
        service_name: baku_s3
    params:
        query:
            template: marketing_cloud_export.sql.jinja2
            variables:
                limit: 10
        data_level: level_3
        upload_path: data/dwh_exports/dwh_data_%Y_%m_%d.csv
        on_conflict: keep
        gpg_encrypt:
            key_source: file
            path: ./my-public-key.txt
            trust: true
            --
            key_source: http
            url: http://my-public-key.com/key.txt
            trust: true
            --
            key_source: text
            text: "-----BEGIN PGP PUBLIC KEY BLOCK----- mQGNBF+ZgiMB..."
            trust: true
        format:
            type: CSV
            delimiter: ','
            quotechar: '"'
    """

    def _parse_input(self):
        self.input_params = self.params["params"]

        self.destination = self.params["destination"]["service_name"]
        self.source = self.params["source"]["service_name"]
        self.source_labels = self.params["source"].get("labels", {})
        self.archive_service = self.params.get("archive", {}).get("service_name")
        self.query_template = self.input_params["query"]["template"]
        self.query_variables = self.input_params["query"].get("variables") or {}
        self.data_level = self.input_params["data_level"]
        self.upload_path = self.input_params["upload_path"]
        self.output_format = self.input_params["format"]
        self.on_conflict = self.input_params.get("on_conflict", "keep")
        self.gpg_encrypt = self.input_params.get("gpg_encrypt", {})

    @retry()
    def _run(self):
        if self.gpg_encrypt and not self.archive_service:
            raise exceptions.InvalidArgumentError("Must provide an archive storage if GPG encryption is enabled.")

        # Initialize Handlers.
        source_handler = self._get_source_handler()
        destination_handler = self._get_destination_handler()
        archive_storage = self._get_archive_storage()
        gpg_handler = self._get_gpg_handler()
        catalog_handler = self._get_catalog_handler()

        # Register GPG key if necessary
        if self.gpg_encrypt:
            gpg_recipient = gpg_handler.import_key(
                source=self.gpg_encrypt["key_source"],
                url=self.gpg_encrypt.get("url"),
                text=self.gpg_encrypt.get("text"),
                trust=self.gpg_encrypt.get("trust"),
                path=os.path.join(self.pipeline_base_directory, str(self.gpg_encrypt.get("path"))),
            )
        else:
            gpg_recipient = None

        # Render query
        query = self._render_upload_query(self.query_template)

        # Fetch data as specified in the query
        self.logger.info("Executing query against source db")
        self.logger.debug(f"query: {query}")
        source_data = source_handler.execute(query, cursor_factory=psycopg2.extras.RealDictCursor)
        first_item, source_data = peek_iter(source_data)
        row_count = 0

        # Format destination path
        file_output = datetime.now(UTC).strftime(self.upload_path)

        # Check whether there are results to be exported or not.
        if first_item:
            if archive_storage:
                row_count, archive_path = self._write_to_archive(
                    archive_handler=archive_storage,
                    catalog_handler=catalog_handler,
                    chunk_iterator=source_data,
                    output_file_name=file_output,
                    **self.output_format,
                )

                self.logger.info(f"Starting file export. Source: {archive_path}. Destination: {file_output}")
                self._write_file_to_destination(
                    destination_handler=destination_handler,
                    source_handler=archive_storage,
                    source_path=archive_path,
                    destination_path=file_output,
                    gpg_recipient=gpg_recipient,
                    gpg_handler=gpg_handler,
                )
            else:
                self.logger.info(f"Starting export of query results. Destination: {file_output}")
                row_count = self._write_query_to_destination(
                    destination_handler=destination_handler,
                    chunk_iterator=source_data,
                    destination_path=file_output,
                    gpg_recipient=gpg_recipient,
                    **self.output_format,
                )

        self.logger.debug(f"{row_count} records writen.")
        self._update_event_info(num_rows_writen=row_count)

    def _write_csv(
        self,
        file_output,
        chunk_iterator: Generator,
        delimiter: str = ",",
        quotechar: str = '"',
        header: bool = True,
        quoting=csv.QUOTE_ALL,
        **output_kwargs,
    ):
        header_content = None
        row_count = 0
        csv_writer = csv.DictWriter(
            file_output, header_content, delimiter=delimiter, quotechar=quotechar, quoting=quoting, **output_kwargs
        )

        for chunk in chunk_iterator:
            if not header_content:
                header_content = [key for key in chunk[0].keys()]
                csv_writer.fieldnames = header_content

            if header and row_count == 0:
                csv_writer.writeheader()

            csv_writer.writerows(chunk)
            row_count += len(chunk)

        return row_count

    def _write_json(
        self,
        file_output,
        chunk_iterator: Generator,
        **output_kwargs,
    ):
        row_count = 0

        for chunk in chunk_iterator:
            for line in chunk:
                file_output.write(json.dumps(line))
                file_output.write("\n")
                row_count += 1

        return row_count

    def _write_to_archive(
        self,
        archive_handler: StorageHandlerInterface,
        catalog_handler: CatalogHandler,
        chunk_iterator: Generator,
        output_file_name: str,
        type: str,
        **output_kwargs,
    ):
        # Temp path: <bucket>/baku/<pipeline_name>/<job_name>/<pipeline_created_date>/<sftp_output>
        created = datetime.fromtimestamp(self.created / 1e6, UTC).strftime("%Y/%m/%d")
        archive_path = (
            f"s3://{archive_handler.bucket_name}/{archive_handler.default_prefix}/"
            f"{self.pipeline_name}/{self.name}/archive/"
            f"{created}/{self.pipeline_id}/"
            f"{output_file_name.replace('.gpg', '')}"  # Archive is not encrypted.
        )

        with archive_handler.open(archive_path, mode="w", newline="", encoding="utf-8") as fout:
            if type.upper() == "CSV":
                row_count = self._write_csv(fout, chunk_iterator, **output_kwargs)
            elif type.upper() == "JSON":
                row_count = self._write_json(fout, chunk_iterator, **output_kwargs)
            else:
                raise exceptions.InvalidArgumentError(f"Unkown format {type}")

        self._write_to_catalog(archive_handler, catalog_handler, archive_path, row_count=row_count)

        return row_count, archive_path

    def _write_file_to_destination(
        self,
        destination_handler: StorageHandlerInterface,
        source_handler: StorageHandlerInterface,
        gpg_handler: GPGHandler,
        source_path: str,
        destination_path: str,
        gpg_recipient: str,
    ):
        with source_handler.open(source_path, mode="rb") as fin:
            with destination_handler.open(
                destination_path, mode="wb", encoding="utf-8", on_conflict=self.on_conflict
            ) as fout:
                if gpg_recipient:
                    content = gpg_handler.encrypt_file(fin, gpg_recipient)
                else:
                    content = fin.read().decode("utf-8")

                fout.write(content)

    def _write_query_to_destination(
        self,
        destination_handler: StorageHandlerInterface,
        chunk_iterator: Generator,
        destination_path: str,
        gpg_recipient: str,
        type: str,
        **output_kwargs,
    ):
        with destination_handler.open(destination_path, mode="w", on_conflict=self.on_conflict) as fout:
            if type.upper() == "CSV":
                row_count = self._write_csv(fout, chunk_iterator, **output_kwargs)
            elif type.upper() == "JSON":
                row_count = self._write_json(fout, chunk_iterator, **output_kwargs)
            else:
                raise exceptions.InvalidArgumentError(f"Unkown format {type}")

        return row_count

    def _write_to_catalog(self, s3_handler, catalog_handler, file_path, **metadata):
        catalog_handler.write_catalog_entry_without_mapping(
            source_type=None,
            destination_metadata={
                "catalog_type": "S3",
                "bucket": s3_handler.bucket_name,
                "file_path": file_path,
                "data_level": self.data_level,
                "batch_id": str(uuid.uuid4()),
                "metadata": metadata,
            },
            check_pipeline_lock=False,
        )

    def _get_source_handler(self):
        handler = self.secrets_handler.get_service(self.source, self.env_config, mode="read")
        handler.update_labels(
            app="baku",
            pipeline_name=self.pipeline_name,
            pipeline_id=self.pipeline_id,
            job_name=self.name,
            job_id=self.id,
        )
        handler.update_labels(**self.source_labels)

        return handler

    def _get_destination_handler(self):
        return self.secrets_handler.get_service(self.destination, self.env_config)

    def _get_gpg_handler(self):
        return GPGHandler()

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

    def _get_archive_storage(self):
        if self.archive_service:
            return self.secrets_handler.get_service(self.archive_service, self.env_config, mode="write")

    def _render_upload_query(self, template_path: str) -> str:
        # TODO: These detault variables are being redefined and duplicated inside jobs.
        # It should be defined in a shared layer.
        template_variables = {
            "default_owner": self.env_config["services"][self.source]["default_owner"],
            "baku_states": BakuState.all,
        }

        template_variables.update(self.query_variables)

        absolute_template_path = read_template_file(self.pipeline_base_directory, template_path)
        template = Template(absolute_template_path)
        query_str = template.render(**template_variables)

        return query_str

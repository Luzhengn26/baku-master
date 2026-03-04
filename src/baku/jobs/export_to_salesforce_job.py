# Python Standard Library
import csv
from collections.abc import Generator
from functools import cached_property
from io import StringIO

# Third Party Dependencies
import psycopg2.extras
from jinja2 import Template

# Baku Dependencies
from baku import exceptions
from baku.jobs import JobInterface
from baku.utils import int_or_none, read_template_file


class ExportToSalesforceJob(JobInterface):
    """Job that fetches data, and exports this data into Salesforce.

    The data acquisition behavior is implemented now via a query to a database, but may be
    changed in the future.
    """

    type = "export-to-salesforce"
    schema = {
        "$id": "export-to-salesforce",
        "properties": {
            "job_type": {
                "const": "ExportToSalesforceJob",
                "description": "Job type identifier, must be 'ExportToSalesforceJob'",
            },
            "depends_on": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of job names that must complete successfully before this job runs",
            },
            "params": {
                "type": "object",
                "properties": {
                    "salesforce_object": {
                        "type": "string",
                        "description": "Name of Salesforce object to upsert records into",
                    },
                    "external_id_field_name": {
                        "type": "string",
                        "description": "Name of external ID field for upsert matching",
                    },
                    "csv_newline_character": {
                        "type": "string",
                        "enum": ["\n", "\r\n"],
                        "default": "\n",
                        "description": "Line ending character for CSV generation",
                    },
                    "timeout": {
                        "type": "integer",
                        "default": 600,
                        "description": "Timeout in seconds for Salesforce bulk job completion",
                    },
                    "polling_interval": {
                        "type": "integer",
                        "default": 3,
                        "description": "Interval in seconds between job status polls",
                    },
                    "upload_query": {
                        "type": "object",
                        "properties": {
                            "template_file": {
                                "type": "string",
                                "format": "jinja2-file",
                                "validators": ["template-path-validator"],
                                "description": "Path to Jinja2 template file containing the SQL query",
                            },
                            "template_string": {
                                "type": "string",
                                "description": "Inline Jinja2 template string containing the SQL query",
                            },
                            "template_variables": {
                                "type": "object",
                                "description": "Variables to render in the Jinja2 template",
                            },
                        },
                    },
                    "on_failure": {
                        "type": "object",
                        "description": "Error code to callback template mapping for handling Salesforce errors",
                        "additionalProperties": {
                            "type": "object",
                            "properties": {
                                "level": {
                                    "type": "string",
                                    "enum": ["error", "warning"],
                                    "description": "Severity level for the error",
                                },
                                "template_file": {
                                    "type": "string",
                                    "description": "Path to template file for error handling",
                                },
                                "template_variables": {
                                    "type": "object",
                                    "description": "Variables to render in the error handling template",
                                },
                            },
                            "required": ["template_file"],
                        },
                    },
                },
                "required": ["salesforce_object", "external_id_field_name", "upload_query"],
            },
            "source": {
                "type": "object",
                "properties": {"type": {"type": "string", "enum": ["service"]}, "service_name": {"type": "string"}},
                "required": ["type", "service_name"],
            },
            "destination": {
                "type": "object",
                "properties": {"type": {"type": "string", "enum": ["service"]}, "service_name": {"type": "string"}},
                "required": ["type", "service_name"],
            },
        },
        "required": ["job_type", "depends_on", "params", "source", "destination"],
    }

    def _parse_input(self):  # noqa: C901
        """Ensure input params are valid."""

        # source query should be passed via params, check these are present
        if not self.params.get("params"):
            raise exceptions.IllegalArgumentError("No input params provided")

        self.parsed_input = self.params["params"]
        self.parsed_input["csv_newline_character"] = self.parsed_input.get("csv_newline_character", "\n")

        # parse source
        source = self.params.get("source", {})
        source_type = source.get("type")
        source_service_name = source.get("service_name")
        source_service = self.env_config["services"].get(source_service_name, {})
        source_service_type = source_service.get("type")

        # parse destination
        destination = self.params.get("destination", {})
        destination_type = destination.get("type")
        destination_service_name = destination.get("service_name")
        destination_service = self.env_config["services"].get(destination_service_name, {})
        destination_service_type = destination_service.get("type")

        # ensure source is valid
        if not source_service:
            raise exceptions.InvalidArgumentError(f"Unknown source service: {source_service_name}")
        if source_service_type != "db":
            raise exceptions.InvalidArgumentError(
                f"Unsupported source service type for SalesforceExportJob: " f"{source_service_type}"
            )

        # ensure destination is valid
        if not destination_service:
            raise exceptions.InvalidArgumentError(f"Unknown destination service: {destination_service_name}")
        if destination_service_type != "salesforce":
            raise exceptions.InvalidArgumentError(
                f"Unsupported destination service type for SalesforceExportJob: " f"{destination_service_type}"
            )

        # safe to go ahead
        self.source_type = source_type
        self.source_service_name = source_service_name
        self.destination_type = destination_type
        self.destination_service_name = destination_service_name

        # parse upload_query string
        self.upload_query = _render_upload_query(
            self.parsed_input["upload_query"], pipeline_base_dir=self.pipeline_base_directory
        )

        # Templates to use as callback with errors from Salesforce.
        self.on_failure = self.parsed_input.get("on_failure", {})

    @cached_property
    def source_handler(self):
        self.logger.info(f"Connecting to source service ({self.source_service_name})")
        return self.secrets_handler.get_service(self.source_service_name, self.env_config)

    @cached_property
    def destination_handler(self):
        self.logger.info(f"Connecting to destination service ({self.destination_service_name})")
        return self.secrets_handler.get_service(self.destination_service_name, self.env_config)

    def _run(self) -> None:  # noqa: C901
        """Fetch specified data, and post it as an ingest job to Salesforce."""
        self.destination_handler.login()

        # fetch data as specified in the query
        self.logger.info("Executing upload_query against source db")
        self.logger.debug(f"upload_query: {self.upload_query}")
        source_data = self.source_handler.execute(
            self.upload_query, cursor_factory=psycopg2.extras.DictCursor, statement_timeout=None
        )

        # generate csv string based on generator returned from source_handler.execute
        csv_data, row_count = _build_csv_string(source_data, newline=self.parsed_input["csv_newline_character"])
        self._update_event_info(num_rows_uploaded=row_count)

        # perform salesforce upsert job
        self.logger.info("Starting and waiting for upsert job on Salesforce Bulk API")
        upsert_response = self.destination_handler.upsert(
            data=csv_data,
            object_name=self.parsed_input["salesforce_object"],
            external_id_field_name=self.parsed_input["external_id_field_name"],
            line_ending=self.parsed_input["csv_newline_character"],
            timeout=self.parsed_input.get("timeout", 600),
            polling_interval=self.parsed_input.get("polling_interval", 3),
        )
        job_id = upsert_response[0]
        job_result = upsert_response[1]

        # Get job info.
        # All these metrics are documented in here:
        #   https://developer.salesforce.com/docs/atlas.en-us.api_bulk_v2.meta/api_bulk_v2/get_job_info.htm
        job_info = self.destination_handler.get_job_info(job_id)
        num_rows_processed = int_or_none(job_info.get("numberRecordsProcessed", None))
        num_rows_failed = int_or_none(job_info.get("numberRecordsFailed", None))

        self._update_event_info(
            salesforce_job_id=job_id,
            num_rows_processed=num_rows_processed,
            num_rows_failed=num_rows_failed,
            total_processing_time=int_or_none(job_info.get("totalProcessingTime", None)),
            apex_processing_time=int_or_none(job_info.get("apexProcessingTime", None)),
            api_active_processing_time=int_or_none(job_info.get("apiActiveProcessingTime", None)),
        )

        # check if job state is successful or not after completion.
        # SF job state will always be JobComplete, even when some or all records failed to process.
        # so, if this is not the case, something unrelated to the CSV data went wrong.
        if job_result != "JobComplete" or None in (num_rows_processed, num_rows_failed):
            raise exceptions.ResourceQueryError(
                f"Unexpected error running upsert job (job state: {job_result}): {job_info}"
            )

        # check if any record has failed to process.
        # if one or more records failed, or if SF processed less records than we uploaded,
        # the job will fail.
        if num_rows_failed > 0 or num_rows_processed != row_count:
            errors = list(self.destination_handler.get_job_failures(job_id))
            self._update_event_info(job_failures=errors)
            self._on_failure(errors, job_id, num_rows_failed, num_rows_processed, row_count)

        self.logger.info(f"Salesforce Job with ID {job_id} completed successfully")

    def _on_failure(self, errors, sf_job_id, num_rows_failed, num_rows_processed, row_count):
        """Handle errors from Salesforce using on_failure templates."""
        error_levels = []

        for error in errors:
            error_code = error["sf__Error"].split(":")[0]
            callback_params = self.on_failure.get(error_code, {})
            error_levels.append(callback_params.get("level", "error").lower())
            default_variables = callback_params.get("template_variables", {})
            custom_variables = {"error": error_code}

            if error_code == "INVALID_EMAIL_ADDRESS":
                invalid_email = error["sf__Error"].split(":")[3].strip()
                custom_variables["invalid_email"] = invalid_email

            if callback_params:
                template = Template(
                    read_template_file(
                        base_directory=self.pipeline_base_directory, filename=callback_params["template_file"]
                    )
                )
                query_str = template.render({**default_variables, **custom_variables})
                self.source_handler.execute(query_str, statement_timeout=None)
            else:
                self.logger.error(f"Unexpected error raised by Salesforce: {error['sf__Error']}.")

        message = f"""
            Salesforce upsert job {sf_job_id} failed: {num_rows_failed} failed records,
            {num_rows_processed} processed records out of {row_count} uploaded records
        """

        if not error_levels or "error" in error_levels:
            raise exceptions.ResourceQueryError(message)
        else:
            self.logger.warning(message.strip())


def _build_csv_string(chunk_iterator: Generator[list[dict]], newline: str = "\n") -> (str, int):
    """Build a csv string from a chunked query result generator.

    Args:
        chunk_iterator (Generator[List[dict], None, None]): generator containing chunked
            results from a query.

    Returns:
        (str, int): the generated CSV string based on the records from `chunk_iterator`, and a
            row count indicating how many records there are in the generated CSV string.
    """
    # FIXME: due to the specificity of this function in regards to expecting results from a
    # DictCursor to determine the header, it means that this job only works with Postgres/Redshift
    # for now.
    header = None
    row_count = 0

    with StringIO() as buf:
        # salesforce only supports double-quotes for quotechar, so leaving this hardcoded
        writer = csv.DictWriter(buf, header, lineterminator=newline, quotechar='"')
        for chunk in chunk_iterator:
            if not header:
                header = [key for key in chunk[0].keys()]
                writer.fieldnames = header
                writer.writeheader()

            # psycopg's DictRow is not directly compatible with csv.DictWriter, so we need to
            # convert it to a real dict before writing.
            chunk = [dict(row) for row in chunk]

            writer.writerows(chunk)
            row_count += len(chunk)

        return buf.getvalue(), row_count


def _render_upload_query(query_dict: dict, pipeline_base_dir: str) -> str:
    """Parse provided upload_query parameters & render the final query

    The template query may be either provided via a file or bare string within the YAML
    definition. Additionally there is support for template variables, which are rendered
    using jinja.

    If both `template_file` and `template_string` are provided, `template_string` is ignored.

    Args:
        query_dict (dict): dict object containing parameters necessary for generating the
            query string. `template_file` and `template_string` are optional but one (and only
            one) of both must be present. `template_variables` is optinal, and if present,
            it will be used for rendering the template. Definition:
                {
                    "template_file"|"template_string": "...",
                    "template_variables": (optional) {
                        "name": "value",
                        ...
                    }
                }

    Raises:
        exceptions.InvalidArgumentError: raised when query_dict structure is invalid.
        OSError: raised when the file specified by `"template_file"` can not be
            opened.

    Returns:
        str: the rendered query to be executed
    """

    # ensure that one (and only one) of "template_file" and "template_string" is supplied
    if not ("template_file" in query_dict) ^ ("template_string" in query_dict):
        raise exceptions.InvalidArgumentError("Either template_file or template_string must be supplied")

    if "template_file" in query_dict:
        try:
            query_str = read_template_file(base_directory=pipeline_base_dir, filename=query_dict["template_file"])
        except OSError as exc:
            raise exceptions.InvalidArgumentError(
                f"Inaccessible or non-existant file ({query_dict['template_file']}) " f"specified."
            ) from exc
    elif "template_string" in query_dict:
        query_str = query_dict["template_string"]

    # if we have variables defined, properly render the upload_query template & overwrite
    if "template_variables" in query_dict:
        template = Template(query_str)
        query_str = template.render(**query_dict["template_variables"])

    return query_str

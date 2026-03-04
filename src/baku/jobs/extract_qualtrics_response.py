"""
Job that uses Qualtrics's APIs to download reports.

The API works asynchronously and requires a basic HTTP authentication, to generate the reports.

@see: https://api.qualtrics.com/
"""

# Python Standard Library
import csv
import json
import uuid
from collections.abc import Generator
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import AnyStr

# Third Party Dependencies
import pytz

# Baku Dependencies
from baku import exceptions
from baku.handlers.catalog import CatalogHandler
from baku.handlers.db import DBHandlerInterface
from baku.handlers.qualtrics import QualtricsHandler
from baku.handlers.storage import StorageHandlerInterface
from baku.jobs import JobInterface


class ExtractQualtricsResponseJob(JobInterface):
    """Extract Qualtrics responses from Qualtrics API."""

    type = "extract-qualtrics-responses-job"
    schema = {
        "$id": "extract-qualtrics-responses-job",
        "properties": {
            "job_type": {"const": "ExtractQualtricsResponseJob"},
            "depends_on": {"type": "array", "items": {"type": "string"}},
            "source": {
                "type": "object",
                "description": "Qualtrics API source configuration",
                "properties": {
                    "type": {"type": "string", "description": "Type of data source (e.g., 'service')"},
                    "service_name": {
                        "type": "string",
                        "description": "Service name referencing Qualtrics API credentials in secrets configuration",
                    },
                },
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
            },
            "params": {
                "type": "object",
                "properties": {
                    "input": {
                        "type": "object",
                        "description": "Qualtrics survey response extraction input parameters",
                        "properties": {
                            "survey_id": {
                                "type": "string",
                                "description": "Qualtrics survey ID to extract responses from",
                            },
                            "default_start_filter": {
                                "type": "string",
                                "description": "Default starting timestamp for extraction when no previous extraction exists",
                            },
                            "max_retry": {
                                "type": "integer",
                                "description": "Maximum number of retry attempts for export operations",
                            },
                            "retry_timeout": {
                                "type": "integer",
                                "description": "Number of seconds to wait between retry attempts",
                            },
                            "empty_retry_timeout_in_seconds": {
                                "type": "integer",
                                "description": "Number of seconds to wait before skipping a batch with no records",
                            },
                            "timestamp_field_name": {
                                "type": "string",
                                "description": "Field name used to track the latest response timestamp (e.g., 'recordedDate')",
                            },
                        },
                        "required": ["survey_id", "timestamp_field_name"],
                    },
                    "output": {"type": "object", "description": "Output file format configuration"},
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
      service_name: qualtrics
    destination:
      type: service
      service_name: baku_s3
    params:
      input:
        survey_id: SV_XXXXXXXXXX
        max_retry: 30
        retry_timeout: 5
        default_start_filter: "2021-12-06T23:59:59"
        download_format: json
        max_batch_hours: 48
        empty_retry_timeout_in_seconds: 259200
        timestamp_field_name: "recordedDate"
      output:
        format: csv
        delimiter: ","
        quotechar: '"'
        header: true
        encoding: utf8
        data_level: level_3
    """

    def _parse_input(self):
        self.destination = self.params["destination"]["service_name"]
        self.source = self.params["source"]["service_name"]

        # input params
        self.input_params = self.params["params"]["input"]
        self.survey_id = self.input_params["survey_id"]
        self.timestamp_field_name = self.input_params["timestamp_field_name"]
        self.max_retry = self.input_params.get("max_retry", 30)
        self.retry_timeout = self.input_params.get("retry_timeout", 5)
        self.default_start_filter = self.input_params.get("default_start_filter", "2020-12-31T23:59:59")
        self.max_batch_hours = self.input_params.get("max_batch_hours", 48)
        self.empty_retry_timeout_in_seconds = self.input_params.get("empty_retry_timeout_in_seconds", 259200)
        # output params
        self.output_config = self.params["params"]["output"]
        self.data_level = self.output_config["data_level"]

    def _run(self):
        # Initialize Handlers.
        catalog_handler = self._get_catalog_handler()
        qualtrics_handler = self._get_qualtrics_handler()
        s3_handler = self._get_s3_handler()

        # get filters and validate limits
        start_filter, stop_filter = self._get_time_filters(catalog_handler)

        # extracting response
        self.logger.info(
            f"Extracting responses for qualtrics survey: {self.survey_id}, for start: {start_filter} and end {stop_filter}"
        )
        response = qualtrics_handler.create_export(self.survey_id, start_filter, stop_filter)
        progress_id = response["response_body"]["result"]["progressId"]

        # downloading response
        self.logger.info("Downloading data")
        download_dir = qualtrics_handler.download_export(
            self.survey_id, progress_id, self.max_retry, self.retry_timeout
        )

        resources = {
            "question": self._parse_survey(qualtrics_handler.get_survey(self.survey_id)),
            "response": self._parse_response_export(download_dir, self.survey_id),
        }

        # initialize catalog_entries for destination here: S3)
        dest_catalog_entries = {}

        # writing files
        batch_id = self._get_batch_id()
        latest_timestamp = self._fetch_latest_timestamp(catalog_handler)
        for key, value in resources.items():
            output_path = self._get_path(s3_handler.bucket_name, key, progress_id, start_filter, stop_filter)
            num_records, latest_timestamp = self._write(
                storage_handler=s3_handler,
                csv_reader=value,
                output_file_name=output_path,
                header=self.output_config["header"],
                fields=[key, "batch_id"],
                csv_delimiter=self.output_config["delimiter"],
                quotechar=self.output_config["quotechar"],
                encoding=self.output_config["encoding"],
                batch_id=batch_id,
                label=key,
                latest_timestamp=latest_timestamp,
            )
            dest_catalog_entries[key] = {
                "output": output_path,
                "num_records": num_records,
            }

            self.logger.debug(f"{num_records} records downloaded.")
            self._update_event_info(current_run=str(latest_timestamp), num_records=num_records)

            # In case no records are found, check if its time to skip the batch
            # and continue.
            if num_records == 0 and key == "response":
                if (datetime.now(pytz.utc) - latest_timestamp).total_seconds() > self.empty_retry_timeout_in_seconds:
                    self.logger.warn(
                        f"No records were found and timeout was reached. Skipping {self.max_batch_hours} hours."
                    )
                    latest_timestamp = latest_timestamp + timedelta(hours=self.max_batch_hours)

        # write to catalog for source_id -> destination_ids
        self._write_to_catalog(
            catalog_handler,
            s3_handler,
            dest_catalog_entries,
            start_filter,
            stop_filter,
            latest_timestamp,
            response["url"],
            response["query"],
            response["response_body"],
            batch_id,
        )

    def _get_qualtrics_handler(self) -> QualtricsHandler:
        handler = self.secrets_handler.get_service(self.source, self.env_config)
        handler.logger = self.logger
        return handler

    def _get_s3_handler(self) -> DBHandlerInterface:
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

    def _get_time_filters(self, catalog_handler):
        start_filter = self._fetch_latest_timestamp(catalog_handler)
        stop_filter = start_filter + timedelta(hours=self.max_batch_hours)

        if stop_filter > datetime.now(pytz.utc):
            self.logger.warn("Qualtrics API stop_filter is in the future. Using current timestamp instead.")
            stop_filter = datetime.now(pytz.utc)

        return start_filter, stop_filter

    def _parse_survey(self, response):
        # get parsed survey questions
        questions = json.loads(response.text)["result"]

        # convert "Questions" dict value to json array
        questions_backup = questions["Questions"]
        questions.pop("Questions", None)
        questions["Questions"] = []

        # just get the question text
        for key, value in questions_backup.items():
            choices = None
            # the choices field is extremely "messed up"
            # 1. there is no fixed pattern
            # 2. sometimes it is a dictionary/sometimes it is a list
            # 3. sometimes the value of the choice is raw sometimes
            # it is enclosed in a dictionary with key as "Display"
            # and then value as the value
            # 4. the idea is to make it uniform as:
            # [{"1": "I like N26"}, "2": {"I don't like N26"}]
            # extract and parse choices
            if "Choices" in value.keys():
                choices = value["Choices"]
                choices_as_list = None

                if isinstance(choices, dict):
                    choices_as_list = [
                        {int(choice_key): choice_value["Display"]} for choice_key, choice_value in choices.items()
                    ]
                elif isinstance(choices, list):
                    choices_as_list = [{i: item["Display"]} for i, item in enumerate(choices)]
                choices = choices_as_list

            # extract question text
            question_text = value["QuestionText"]

            questions["Questions"].append({key: {"description": question_text, "choices": choices}})

        yield {"question": questions}

    def _parse_response_export(self, file_path: AnyStr, survey_id: AnyStr, encoding: str = "utf-8"):
        """Read Survey files."""
        # TODO: allow more formats, now only in json format as csv download was broken
        #  (multiline due to weird responses)
        for file in Path(file_path).glob("**/*.json"):
            with open(file, encoding=encoding) as f:
                data = json.load(f)
                for response in data["responses"]:
                    # add survey_id
                    response["surveyId"] = survey_id
                    # add responses in a list
                    response["values"]["responses"] = []

                    for key, value in response["values"].items():
                        if key.startswith("QID"):
                            response["values"]["responses"].append({key: str(value).replace("\n", " ")})

                    yield {"response": response}

    # generics --------------------------------------------------------------
    def _write(
        self,
        storage_handler: StorageHandlerInterface,
        csv_reader: Generator,
        output_file_name: str,
        header: bool,
        fields: list,
        csv_delimiter: str,
        quotechar: str,
        encoding: str,
        batch_id: str,
        label: str,
        latest_timestamp: datetime,
        quoting=csv.QUOTE_ALL,
    ):
        num_records = 0
        latest_timestamp_prev = latest_timestamp
        with storage_handler.open(uri=output_file_name, mode="w", newline="", encoding=encoding) as fout:
            csv_writer = csv.DictWriter(
                fout, fieldnames=fields, delimiter=csv_delimiter, quotechar=quotechar, quoting=quoting
            )

            if header:
                csv_writer.writeheader()

            for record in csv_reader:
                num_records += 1

                if label == "response":
                    # cropping the timestamp value
                    # sometimes the timestamps are %Y-%m-%dT%H:%M:%SZ and sometimes %Y-%m-%dT%H:%M:%S.%fZ
                    timestamp = datetime.strptime(
                        record[label]["values"][self.timestamp_field_name][0:19], "%Y-%m-%dT%H:%M:%S"
                    )
                    # Make sure both timestamps are in UTC before comparing to each other.
                    utc_timestamp = timestamp.astimezone(pytz.utc)
                    utc_latest_timestamp = latest_timestamp.astimezone(pytz.utc)
                    latest_timestamp = max(utc_timestamp, utc_latest_timestamp)

                record[label] = json.dumps(record[label])
                record["batch_id"] = batch_id
                csv_writer.writerow(record)

        # Edge case: what if utc_timestamp and utc_latest_timestamp are exactly the same until seconds
        # latest_timestamp becomes the same as usual
        # so (timestamp = latest_timestamp) condition creates a limbo
        # comes from this line: latest_timestamp = max(utc_timestamp, utc_latest_timestamp)
        if latest_timestamp == latest_timestamp_prev and label == "response" and num_records >= 1:
            latest_timestamp = latest_timestamp + timedelta(seconds=1)

        return num_records, latest_timestamp

    def _fetch_latest_timestamp(self, catalog: CatalogHandler) -> str:
        last_entry = catalog.get_latest_api_entry(
            self.pipeline_name, self.name, select="metadata -> 'latest_timestamp'"
        )

        if last_entry is not None and last_entry[0] is not None:
            return datetime.strptime(last_entry[0], "%Y-%m-%dT%H:%M:%S%z")
        else:
            self.logger.warn(f"Couldn't find any entry for {self.pipeline_name}/{self.name} in catalog.")

            if self.default_start_filter is not None:
                self.logger.warn(f"Using default checkpoint from pipeline config. {self.default_start_filter}")
                return pytz.utc.localize(datetime.strptime(self.default_start_filter, "%Y-%m-%dT%H:%M:%S"))

        raise exceptions.BakuError("Can't find latest qualtrics import timestamp.")

    def _write_to_catalog(
        self,
        catalog_handler,
        s3_handler,
        dest_entries,
        start_filter,
        stop_filter,
        latest_timestamp,
        url,
        query,
        response_body,
        batch_id,
    ):
        # write catalog entry here
        source_ids = None
        for key, value in dest_entries.items():
            _, source_ids, _ = catalog_handler.write_catalog_entry(
                source_metadata={
                    "catalog_type": "API",
                    "url": url,
                    "query": query,
                    "request_body": "",
                    "response_body": response_body,
                    "request_headers": "",
                    "response_headers": "",
                    "metadata": {
                        "start_filter": start_filter.strftime("%Y-%m-%dT%H:%M:%S%z"),
                        "stop_filter": stop_filter.strftime("%Y-%m-%dT%H:%M:%S%z"),
                        "latest_timestamp": latest_timestamp.strftime("%Y-%m-%dT%H:%M:%S%z"),
                    },
                },
                source_ids=source_ids,
                destination_metadata={
                    "catalog_type": "S3",
                    "bucket": s3_handler.bucket_name,
                    "file_path": value["output"],
                    "data_level": self.data_level,
                    "batch_id": batch_id,
                    "metadata": {
                        "latest_timestamp": latest_timestamp.strftime("%Y-%m-%dT%H:%M:%S%z"),
                        "num_records": value["num_records"],
                    },
                    "label": key,
                },
                label=key,
                check_pipeline_lock=False,
            )

    def _get_path(self, bucket_name, key, progress_id, start_filter, stop_filter):
        start_unixtime = int(start_filter.timestamp())
        stop_unixtime = int(stop_filter.timestamp())
        return (
            f"s3://{bucket_name}/baku/"
            f"{self.pipeline_name}/{self.name}/"
            f"{self.data_level}/{date.today().strftime('%Y-%m-%d')}/"
            f"{key}_{progress_id}_{start_unixtime}_{stop_unixtime}.csv"
        )

    def _get_batch_id(self) -> str:
        return str(uuid.uuid4())

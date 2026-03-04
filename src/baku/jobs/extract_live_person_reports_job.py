# Python Standard Library
import csv
import json
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from functools import cached_property
from pathlib import Path
from uuid import uuid4

# Third Party Dependencies
from requests import Response

# Baku Dependencies
from baku.exceptions import InvalidArgumentError, LivePersonTimeFrameException
from baku.handlers.catalog import CatalogHandler
from baku.handlers.live_person import LivePersonHandler
from baku.handlers.storage import AWSS3Handler
from baku.jobs import JobInterface
from baku.utils import peek_iter, retry

RFC3339_DT_FORMAT = "%Y-%m-%dT%H:%M:%S.%fZ"


class ExtractLivePersonReportJob(JobInterface):
    """Extract reports from the Live Person API.

    By design, this job produces a CSV file with one column "records",
    where each line is a json-like object from a corresponding API response.

    Example job configuration:
    --------------------------
      extract-agent-activity-status-changes:
        job_type: ExtractLivePersonReportJob
        depends_on: []
        source:
          type: service
          service_name: live_person                                 -> 1
        destination:
          type: service
          service_name: baku_s3_api                                 -> 2
        params:
          input:
            domain_api_name: Agent Activity API                     -> 3
            method_name: Get Status Changes                         -> 4
            default_fetch_start: '2024-02-01T00:00:00.000Z'         -> 5
            source_latency_minutes: 1                               -> 6
            max_batch_hours: 1                                      -> 7
            request_query_parameters:                               -> 8
              limit: 1000
            request_body_parameters:                                -> 9
          output:
            data_level: level_3
            compression: gzip


    Explanation:
    ------------
    1. Configured LivePerson service
    2. Configured storage service
    3. Domain API name:
            e.g. Agent Metrics API
            ref: https://developers.liveperson.com/agent-activity-api-overview.html
    4. API Method name: Each Domain API supports at least one specific endpoint that named after
            corresponding API method in the LivePerson documentation
            e.g. Agent List
            ref. https://developers.liveperson.com/agent-metrics-api-methods-agent-list.html
    5. [Optional] Default fetch timestamp
    6. [Optional] Different Domain API supports different latency.
            e.g. Messaging Interactions API - supports filtering on Session Data Events only with 2 hours latency
    7. [Optional] Max hours requested for batch of data
    8. [Optional] Request query parameters
    9. [Optional] Request body parameters
    """

    type = "extract-live-person-report-job"
    schema = {
        "$id": type,
        "type": "object",
        "properties": {
            "job_type": {
                "const": "ExtractLivePersonReportJob",
                "description": "Job type identifier, must be 'ExtractLivePersonReportJob'",
            },
            "depends_on": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of job names that must complete successfully before this job runs",
            },
            "source": {
                "type": "object",
                "description": "LivePerson API source configuration",
                "properties": {
                    "type": {"type": "string"},
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured LivePerson service",
                    },
                },
                "required": ["type", "service_name"],
            },
            "destination": {
                "type": "object",
                "description": "S3 destination configuration for extracted data",
                "properties": {
                    "type": {"type": "string"},
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured S3 service",
                    },
                },
                "required": ["type", "service_name"],
            },
            "params": {
                "type": "object",
                "properties": {
                    "input": {
                        "type": "object",
                        "description": "LivePerson API extraction parameters",
                        "properties": {
                            "domain_api_name": {
                                "type": "string",
                                "description": "LivePerson Domain API name (e.g., 'Agent Activity API', 'Messaging Interactions API')",
                            },
                            "method_name": {
                                "type": "string",
                                "description": "API method name for the specified domain (e.g., 'Get Status Changes', 'Conversations')",
                            },
                            "default_fetch_start": {
                                "type": ["string", "integer"],
                                "description": "Default starting timestamp for first extraction (RFC3339 format or Unix timestamp)",
                            },
                            "request_query_parameters": {
                                "type": "object",
                                "description": "Query parameters to include in API requests (e.g., limit, offset)",
                            },
                            "request_body_parameters": {
                                "type": "object",
                                "description": "Body parameters to include in API requests for POST methods",
                            },
                            "source_latency_minutes": {
                                "type": "integer",
                                "description": "API data latency in minutes (e.g., Messaging Interactions API has 120-minute latency)",
                            },
                            "max_batch_hours": {
                                "type": "integer",
                                "description": "Maximum hours of data to request per batch",
                            },
                        },
                        "required": ["domain_api_name", "method_name"],
                        "oneOf": [
                            {
                                "properties": {
                                    "domain_api_name": {"const": "Agent Activity API"},
                                    "method_name": {"const": "Get Status Changes"},
                                },
                            },
                            {
                                "properties": {
                                    "domain_api_name": {"const": "Messaging Interactions API"},
                                    "method_name": {"const": "Conversations"},
                                },
                            },
                            {
                                "properties": {
                                    "domain_api_name": {"const": "Messaging Operations API"},
                                    "method_name": {
                                        "enum": [
                                            "Messaging Conversations",
                                            "Messaging Agent Segment",
                                            "Messaging CSAT Distribution",
                                            "Messaging Skill Segment",
                                        ]
                                    },
                                },
                            },
                        ],
                    },
                    "output": {
                        "type": "object",
                        "description": "Output file format specification",
                        "properties": {
                            "data_level": {
                                "type": "string",
                                "enum": ["level_3", "level_4"],
                                "description": "Data sensitivity classification level",
                            },
                            "compression": {
                                "type": "string",
                                "enum": ["gzip"],
                                "description": "Compression algorithm for output files",
                            },
                            "encoding": {
                                "type": "string",
                                "description": "Character encoding (e.g., 'UTF8')",
                            },
                            "delimiter": {
                                "type": "string",
                                "description": "CSV field delimiter character",
                            },
                            "quotechar": {
                                "type": "string",
                                "description": "CSV quote character for escaping",
                            },
                        },
                    },
                },
                "required": ["input", "output"],
            },
        },
        "required": ["job_type"],
    }

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        # placeholders
        self._response_metadata: dict | None = None

    def _parse_input(self) -> None:
        self.source: str = self.params["source"]["service_name"]
        self.destination: str = self.params["destination"]["service_name"]

        # input parameters - LivePerson Report parameters
        self.input_params: dict = self.params["params"]["input"]
        self.domain_api_name: str = self.input_params["domain_api_name"]
        self.method_name: str = self.input_params["method_name"]
        self.default_fetch_start: int | str | None = self.input_params.get("default_fetch_start", None)
        self.source_latency_minutes: int = self.input_params.get("source_latency_minutes", 1)
        self.max_batch_hours: int = self.input_params.get("max_batch_hours", 24)
        self.request_body_parameters: dict = self.input_params.get("request_body_parameters", {})
        self.request_query_parameters: dict = {
            **self.default_query_parameters,
            **self.input_params.get("request_query_parameters", {}),
        }

        # Agent Activity API method specific parameters
        self.fetch_end: str = self.input_params.get("fetch_end", "9999-01-01T00:00:00.000Z")

        # output params
        self.output_config: dict = self.params["params"]["output"]
        self.output_encoding: str = self.output_config.get("encoding", "utf-8")
        self.output_delimiter: str = self.output_config.get("delimiter", ",")
        self.output_quotechar: str = self.output_config.get("quotechar", '"')
        self.output_compression: str | None = self.output_config.get("compression")
        self.data_level: str | None = self.output_config.get("data_level", "level_4")

        match self.output_compression:
            case None:
                self.file_extension = "csv"
            case "gzip":
                self.file_extension = "csv.gz"
            case _:
                raise InvalidArgumentError(
                    f'Invalid output compression. Only "gzip" or None is supported. Got "{self.output_compression}"'
                )

    @retry()
    def _run(self) -> None:
        # select generator based on domain and method name
        records = self.data_generator_factory()

        # write records down to s3
        output_file = self._write_to_s3(records)

        if output_file is None:
            self.logger.info(f"Wrote file to S3 and catalog: {output_file}")
        else:
            self.logger.info("There are no files written to S3 and catalog")

    def data_generator_factory(self) -> Generator:
        """
        Retrieve a generator based on the domain name and method name properties of the job instance.

        Returns:
            Generator: An instance of a generator function corresponding to the matched case.

        Raises:
            ValueError: If the combination of domain and method does not correspond to a known case.
        """
        match (self.domain_api_name, self.method_name):
            case ("Agent Activity API", "Get Status Changes"):
                return self.__agent_activity_get_status_changes()
            case ("Messaging Interactions API", "Conversations"):
                return self.__messaging_interactions_conversations()
            case ("Messaging Operations API", "Messaging Conversations"):
                return self.__messaging_operations_api_messaging_conversations()
            case ("Messaging Operations API", "Messaging Agent Segment"):
                return self.__messaging_operations_api_messaging_agent_segment()
            case ("Messaging Operations API", "Messaging CSAT Distribution"):
                return self.__messaging_operations_api_messaging_csat_distribution()
            case ("Messaging Operations API", "Messaging Skill Segment"):
                return self.__messaging_operations_api_messaging_skill_segment()
            case _:
                ValueError(
                    f"Invalid combination of domain '{self.domain_api_name}' and method '{self.method_name}'. "
                    "No matching generator found."
                )

    def _write_to_s3(self, records: Generator[dict]) -> str | None:
        """
        This method iterates over the LivePerson data generator and writes data to S3. Every written file will be
        written to baku catalogs

        Args:
            records: Generator - LivePerson records

        Returns:
            List of paths of written files

        """
        try:
            _, records = peek_iter(records)
        except LivePersonTimeFrameException:
            return

        output_file = "s3://" + str(
            Path(
                self.destination_handler.bucket_name,
                self.destination_handler.default_prefix,
                self.pipeline_name,
                self.name,
                self.data_level,
                (
                    f"{self.domain_api_name.replace(' ', '_')}_{self.method_name.replace(' ', '_')}"
                    f"_{int(datetime.now().timestamp())}.{self.file_extension}"
                ),
            )
        )

        # All results will be stored as jsons in the CSV with only column named "records"
        csv_column_name = "records"

        n_rows = 0
        with self.destination_handler.open(output_file, "w", newline="", encoding=self.output_encoding) as f_out:
            writer = csv.writer(
                f_out,
                quotechar=self.output_quotechar,
                quoting=csv.QUOTE_MINIMAL,
                delimiter=self.output_delimiter,
            )
            writer.writerow([csv_column_name])
            for record in records:
                writer.writerow([json.dumps(record)])
                n_rows += 1

        self.catalog_handler.write_catalog_entry(
            source_metadata={
                "catalog_type": "API",
                "url": self._request_metadata["request.url"],
                "query": self.request_query_parameters,
                "request_body": self._request_metadata["request.body"],
                "response_body": self._request_metadata["response.body"],
                "request_headers": self._request_metadata["request.headers"],
                "response_headers": self._request_metadata["response.headers"],
                "metadata": {**self._request_metadata["metadata"], "num_records": n_rows},
            },
            source_ids=None,
            destination_metadata={
                "catalog_type": "S3",
                "bucket": self.destination_handler.bucket_name,
                "file_path": output_file,
                "data_level": self.data_level,
                "batch_id": self.batch_id,
                "metadata": {
                    "num_records": n_rows,
                },
            },
            check_pipeline_lock=False,
        )

        return output_file

    def __agent_activity_get_status_changes(self) -> Generator[dict]:
        """
        This method addresses to the LivePerson Agent Activity API domain and fetch data
        from "Get Status Changes" method.

        ref: https://developers.liveperson.com/agent-activity-api-methods-get-status-changes.html

        This endpoint requires following parameters to be provided:
        - source - Used to describe the originator of the call.
                   The source name should be unique for every project or process within the organization
        - from (in RFC 3339 date-time string format)
        - to   (in RFC 3339 date-time string format)

        API Response example:

        {
          "_metadata": {
            "references": [{
              "rel": "self",
              "href": "https://domain.agent-activity.liveperson.net/api/v2/..."
            },
              {
                "rel": "first",
                "href": "https://domain.agent-activity.liveperson.net/api/v2/"
              }
            ]
          },
          "timeframe": {
            "startTime": "2022-02-24T00:00:00Z",
            "endTime": "2022-03-16T10:00:00Z",
            "startTimeL": "1645660800000",
            "endTimeL": "1647424800000"
          },
          "stateChanges": [
            {
              "agentId": 3252247132,
              "employeeId": "543acbc",
              "agentLoginName": "test@liveperson.com",
              "agentUserName": "nirle",
              "agentGroupId": 12345,
              "time": "2022-03-13T10:18:51.625Z",
              "sessionId": -1,
              "sequenceNumber": -1,
              "statusType": 3,
              "statusSubType": 0,
              "statusReasonId": 0,
              "statusReasonText": "",
              "prevStatusChangeTime": null
            },
            {
              "agentId": 3252247132,
              .....
            },
          ]
        }

        Returns:
            Generator - LivePerson records
        """
        status_changes_url = "https://{domain}/api/v2/account/{account_id}/status-changes".format(  # noqa: UP032
            domain=self.live_person_handler.get_domain_uri(domain_api_name=self.domain_api_name),
            account_id=self.live_person_handler.account_id,
        )

        # Getting from / to from catalog
        dt_from = datetime.strptime(self._get_fetch_start("query -> 'to'"), RFC3339_DT_FORMAT).astimezone(
            UTC
        ) + timedelta(
            microseconds=1000  # need to add 1ms to avoid overlaps since from/to are not strict inequalities
        )

        dt_to = min(
            dt_from + timedelta(hours=self.max_batch_hours),
            datetime.now(UTC) - timedelta(minutes=self.source_latency_minutes),
            datetime.strptime(self.fetch_end, RFC3339_DT_FORMAT).astimezone(UTC),
        )

        if dt_from >= dt_to:
            self.logger.warning(f"Skipping. 'from'={dt_from} datetime parameter is greater then 'to'={dt_to}")
            raise LivePersonTimeFrameException

        self.request_query_parameters |= {
            "from": dt_from.strftime(RFC3339_DT_FORMAT),
            "to": dt_to.strftime(RFC3339_DT_FORMAT),
        }

        response = self.live_person_handler.get(status_changes_url, query_params=self.request_query_parameters)
        self._request_metadata = self._get_request_metadata(status_changes_url, response)

        yield from response.json()["stateChanges"]

        while (next_ref_url := self._get_next_reference(response)) is not None:
            self.logger.info(f'Fetching data from the page #{self._request_metadata["metadata"]["num_requests"] + 1}')
            response = self.live_person_handler.get(next_ref_url)
            self._request_metadata["metadata"]["num_requests"] += 1
            yield from response.json()["stateChanges"]

    def __messaging_interactions_conversations(self) -> Generator[dict]:
        """
        This method addresses to the LivePerson Messaging Interactions API domain and fetch data
        from "Conversations" method.

        ref: https://developers.liveperson.com/messaging-interactions-api-methods-conversations.html

        This endpoint requires following parameters to be provided:
        # Query parameters:
        - source - Used to describe the originator of the call.
                   The source name should be unique for every project or process within the organization

        # Body parameters:
        - start {from, to} - Conversation’s start time range. Value should be an epoch time in milliseconds.

        API Response example:

        {
          "_metadata": {
          "count": 1,
          "self": {
            "rel": "self",
            "href": "https://domain.lp.com/messaging_history/api/account/..."
          },
          "next": {
            "rel": "next",
            "href": "https://domain.lp.com/messaging_history/api/account/..."
          },
          "shardsStatusResult": {
            "partialResult": false
          }
          },
          "conversationHistoryRecords": [
          {
            "info": {
            "startTime": "2016-08-29 14:30:24.565+0000",
            "startTimeL": 1472481024565,
            "endTime": "2016-08-29 19:58:24.565+0000",
            "endTimeL": 1472500733000,
            "conversationEndTime": "2016-08-29 18:58:24.565+0000",
            "conversationEndTimeL": 1472497133000,
            "fullDialogEndTime": "2016-08-29 19:58:24.565+0000",
            "fullDialogEndTimeL": 1472500733000,
            "duration": 78970,
            ....
            }]
        }
        """
        conversations_url = (
            "https://{domain}/messaging_history/api/account/{account_id}/conversations/search".format(  # noqa: UP032
                domain=self.live_person_handler.get_domain_uri(domain_api_name=self.domain_api_name),
                account_id=self.live_person_handler.account_id,
            )
        )

        # Conversation API requires parameters:
        #   - start {from, to} - Conversation’s start time range. Value should be an epoch time in milliseconds.
        # Unfortunately parameters start {from, to} don't allow us to fetch incremental updates,
        # but only newly created conversation.
        # To tackle this problem, we use an optional parameter `latestUpdateTime` - the earliest time
        # the conversation was updated (e.g, all conversations which were updated between the current time and 19:00
        # yesterday and no earlier)

        # Because old conversations may changed we need to include them in the scope of our API request
        lookback_window_days = 80
        start_ts_from = self.get_curr_timestamp() - (lookback_window_days * 24 * 60 * 60 * 1000)
        if (
            catalog_query_result := self.catalog_handler.get_latest_api_entry(
                source_pipeline_name=self.pipeline_name,
                source_job_name=self.name,
                select="request_body -> 'latestUpdateTime' -> 'to'",
            )
        ) is not None:
            last_update_ts_from = catalog_query_result[0]
        else:
            self.logger.info(
                f"No fetch start entry found in the API catalog for {self.domain_api_name} / {self.method_name}. "
                f"current_timestamp - {lookback_window_days} days will be used."
            )
            last_update_ts_from = start_ts_from

        last_update_ts_to = min(
            last_update_ts_from + (self.max_batch_hours * 60 * 60 * 1000),
            self.get_curr_timestamp() - (self.source_latency_minutes * 60 * 1000),
        )
        # Getting from / to from catalog
        # From/to value is rounded to the last/next 10 minutes, respectively on the API side.
        # in order to avoid confusion between requests and response (e.g. records in response may have
        # start timestamp less than specified in the body params) we need to define from/to parameters already rounded
        # to the last/next 10 minutes
        last_update_ts_to = last_update_ts_to - (last_update_ts_to % 600_000)

        if last_update_ts_from >= last_update_ts_to:
            self.logger.warning(
                f"Skipping. 'from'={last_update_ts_from} datetime parameter is greater then 'to'={last_update_ts_to}"
            )
            raise LivePersonTimeFrameException

        self.request_body_parameters = {
            "latestUpdateTime": {"from": last_update_ts_from, "to": last_update_ts_to},
            "start": {"from": start_ts_from, "to": last_update_ts_to},
            **self.request_body_parameters,
        }

        response = self.live_person_handler.post(
            conversations_url,
            query_params=self.request_query_parameters,
            body_params=self.request_body_parameters,
        )

        self._request_metadata = self._get_request_metadata(conversations_url, response, decode_request_body=True)

        yield from response.json()["conversationHistoryRecords"]

        while (next_ref_url := response.json()["_metadata"].get("next", {}).get("href")) is not None:
            self.logger.info(f'Fetching data from the page #{self._request_metadata["metadata"]["num_requests"] + 1}')
            response = self.live_person_handler.post(next_ref_url, body_params=self.request_body_parameters)
            self._request_metadata["metadata"]["num_requests"] += 1
            yield from response.json()["conversationHistoryRecords"]

    def __messaging_operations_api_messaging_conversations(self) -> Generator[dict]:
        """
        This method addresses to the LivePerson Messaging Operations API domain and fetch data
        from "Messaging Conversation" method.

        ref: https://developers.liveperson.com/messaging-operations-api-methods-messaging-conversation.html

        This endpoint requires following parameters to be provided:
        # Query parameters:
        - timeframe - The time range (in minutes) by which the data can be filtered. Where: end time is the current time
                      and the start time = end time – timeframe. The maximum timeframe value is 1440 minutes (24 hours).
        - v - version of API e.g. v=1

        # IMPORTANT: Methods relies on the current timestamp on the server side
                     so making idempotent requests is not supported.
                     It also means that there is no way to retrieve the historical data.

        TODO: add example of returning json value
        """
        messaging_conversations_url = (
            "https://{domain}/operations/api/account/{account_id}/msgconversation".format(  # noqa: UP032
                domain=self.live_person_handler.get_domain_uri(domain_api_name=self.domain_api_name),
                account_id=self.live_person_handler.account_id,
            )
        )

        curr_timestamp_mls = self.get_curr_timestamp()
        response = self.live_person_handler.get(
            messaging_conversations_url,
            query_params=self.request_query_parameters,
        )

        self._request_metadata = self._get_request_metadata(messaging_conversations_url, response)

        if "metricsByIntervals" in response.json().keys():
            yield from map(
                lambda record: {
                    "is_metrics_totals": False,
                    "extract_interval_minutes": self.request_query_parameters["interval"],
                    "extract_timeframe_minutes": self.request_query_parameters["timeframe"],
                    "extract_timestamp": curr_timestamp_mls,
                    "interval_timestamp": record["timestamp"],
                    **record["metricsData"]["metricsTotals"],
                },
                response.json()["metricsByIntervals"],
            )

        yield {
            "is_metrics_totals": True,
            "extract_interval_minutes": None,
            "extract_timeframe_minutes": self.request_query_parameters["timeframe"],
            "extract_timestamp": curr_timestamp_mls,
            "interval_timestamp": None,
            **response.json()["metricsTotals"],
        }

    def __messaging_operations_api_messaging_agent_segment(self) -> Generator[dict]:
        """
        This method addresses to the LivePerson Messaging Operations API domain and fetch data
        from "Messaging Agent Segment" method.

        ref: https://developers.liveperson.com/messaging-operations-api-methods-messaging-agent-segment.html

        This endpoint requires following parameters to be provided:
        # Query parameters:
        - timeframe - The time range (in minutes) by which the data can be filtered. Where: end time is the current time
                      and the start time = end time – timeframe. The maximum timeframe value is 1440 minutes (24 hours).
        - v - version of API e.g. v=1

        # IMPORTANT: Methods relies on the current timestamp on the server side
                     so making idempotent requests is not supported.
                     It also means that there is no way to retrieve the historical data.

        TODO: add example of returning json value
        """
        messaging_agent_segment_url = (
            "https://{domain}/operations/api/account/{account_id}/msgagentsegments".format(  # noqa: UP032
                domain=self.live_person_handler.get_domain_uri(domain_api_name=self.domain_api_name),
                account_id=self.live_person_handler.account_id,
            )
        )

        if self.request_query_parameters.get("interval") is not None:
            # TODO: implement 'interval' support once LP start to return non empty data
            raise NotImplementedError("Parameter 'interval' is not supported.")

        curr_timestamp_mls = self.get_curr_timestamp()
        response = self.live_person_handler.get(
            messaging_agent_segment_url,
            query_params=self.request_query_parameters,
        )
        self._request_metadata = self._get_request_metadata(messaging_agent_segment_url, response)

        for agent_id, agent_metrics in response.json()["agentsMetrics"]["metricsPerAgent"].items():
            yield {
                "is_metrics_totals": False,
                "extract_timeframe_minutes": self.request_query_parameters["timeframe"],
                "extract_timestamp": curr_timestamp_mls,
                "agent_id": agent_id,
                **agent_metrics,
            }

        yield {
            "is_metrics_totals": True,
            "timeframe_minutes": self.request_query_parameters["timeframe"],
            "extract_timestamp": curr_timestamp_mls,
            "agent_id": None,
            **response.json()["metricsTotal"],
        }

    def __messaging_operations_api_messaging_csat_distribution(self) -> Generator[dict]:
        """
        This method addresses to the LivePerson Messaging Operations API domain and fetch data
        from "Messaging CSAT Distribution" method.

        ref: https://developers.liveperson.com/messaging-operations-api-methods-messaging-csat-distribution.html

        This endpoint requires following parameters to be provided:
        # Query parameters:
        - timeframe - The time range (in minutes) by which the data can be filtered. Where: end time is the current time
                      and the start time = end time – timeframe. The maximum timeframe value is 1440 minutes (24 hours).
        - v - version of API e.g. v=1

        # IMPORTANT: Methods relies on the current timestamp on the server side
                     so making idempotent requests is not supported.
                     It also means that there is no way to retrieve the historical data.

        TODO: add example of returning json value
        """
        messaging_csat_distribution_url = (
            "https://{domain}/operations/api/account/{account_id}/msgcsatdistribution".format(  # noqa: UP032
                domain=self.live_person_handler.get_domain_uri(domain_api_name=self.domain_api_name),
                account_id=self.live_person_handler.account_id,
            )
        )

        if self.request_query_parameters.get("skillIds") is not None:
            # TODO: implement 'skillIds' support once LP start to return non empty data
            raise NotImplementedError("Parameter 'skillIds' is not supported.")

        curr_timestamp_mls = self.get_curr_timestamp()
        response = self.live_person_handler.get(
            messaging_csat_distribution_url,
            query_params=self.request_query_parameters,
        )
        self._request_metadata = self._get_request_metadata(messaging_csat_distribution_url, response)

        for agent_id, agent_metrics in response.json()["agentsMetrics"]["metricsPerAgent"].items():
            yield {
                "is_metrics_totals": False,
                "extract_timeframe_minutes": self.request_query_parameters["timeframe"],
                "extract_timestamp": curr_timestamp_mls,
                "agent_id": agent_id,
                **agent_metrics,
            }

        yield {
            "is_metrics_totals": True,
            "extract_timeframe_minutes": self.request_query_parameters["timeframe"],
            "extract_timestamp": curr_timestamp_mls,
            "agent_id": None,
            **response.json()["agentsMetrics"]["metricsTotals"],
        }

    def __messaging_operations_api_messaging_skill_segment(self) -> Generator[dict]:
        """
        This method addresses to the LivePerson Messaging Operations API domain and fetch data
        from "Messaging Skill Segment" method.

        ref: https://developers.liveperson.com/messaging-operations-api-methods-messaging-skill-segment.html

        This endpoint requires following parameters to be provided:
        # Query parameters:
        - timeframe - The time range (in minutes) by which the data can be filtered. Where: end time is the current time
                      and the start time = end time – timeframe. The maximum timeframe value is 1440 minutes (24 hours).
        - v - version of API e.g. v=1

        # IMPORTANT: Methods relies on the current timestamp on the server side
                     so making idempotent requests is not supported.
                     It also means that there is no way to retrieve the historical data.

        TODO: add example of returning json value
        """
        messaging_skill_segment_url = (
            "https://{domain}/operations/api/account/{account_id}/msgskillsegments".format(  # noqa: UP032
                domain=self.live_person_handler.get_domain_uri(domain_api_name=self.domain_api_name),
                account_id=self.live_person_handler.account_id,
            )
        )

        curr_timestamp_mls = self.get_curr_timestamp()
        response = self.live_person_handler.get(
            messaging_skill_segment_url,
            query_params=self.request_query_parameters,
        )
        self._request_metadata = self._get_request_metadata(messaging_skill_segment_url, response)

        if "metricsByIntervals" in response.json().keys():
            for interval_record in response.json()["metricsByIntervals"]:
                interval_timestamp_mls = interval_record["timestamp"]
                for skill_id, skill_metrics in interval_record["metricsData"]["skillsMetrics"].items():
                    # yield aggregated metrics in breakdown by skill ID and interval value
                    yield {
                        "is_timeframe_summary": False,
                        "is_skills_summary": False,
                        "extract_interval_minutes": self.request_query_parameters["interval"],
                        "extract_timeframe_minutes": self.request_query_parameters["timeframe"],
                        "extract_timestamp": curr_timestamp_mls,
                        "interval_timestamp": interval_timestamp_mls,
                        "skill_id": skill_id,
                        **skill_metrics,
                    }
                # yield aggregated metrics in breakdown interval value
                yield {
                    "is_timeframe_summary": False,
                    "is_skills_summary": True,
                    "extract_interval_minutes": self.request_query_parameters["interval"],
                    "extract_timeframe_minutes": self.request_query_parameters["timeframe"],
                    "extract_timestamp": curr_timestamp_mls,
                    "interval_timestamp": interval_timestamp_mls,
                    "skill_id": None,
                    **interval_record["metricsData"]["metricsTotal"],
                }

        for skill_id, skill_metrics in response.json()["timeframeSummary"]["skillsMetrics"].items():
            # yield aggregated metrics for the whole timeframe period in breakdown by skill ID
            yield {
                "is_timeframe_summary": True,
                "is_skills_summary": False,
                "extract_interval_minutes": self.request_query_parameters["interval"],
                "extract_timeframe_minutes": self.request_query_parameters["timeframe"],
                "extract_timestamp": curr_timestamp_mls,
                "interval_timestamp": None,
                "skill_id": skill_id,
                **skill_metrics,
            }
        # yield aggregated metrics for the whole timeframe period
        yield {
            "is_timeframe_summary": True,
            "is_skills_summary": True,
            "extract_interval_minutes": self.request_query_parameters["interval"],
            "extract_timeframe_minutes": self.request_query_parameters["timeframe"],
            "extract_timestamp": curr_timestamp_mls,
            "interval_timestamp": None,
            "skill_id": None,
            **response.json()["timeframeSummary"]["metricsTotal"],
        }

    def _get_fetch_start(self, select_statement: str) -> int | str:
        """
        Retrieve a fetch start parameter for the next API call

        Args:
            select_statement: str - SQL select statement for fetching value from the api catalog

        Returns:
            fetch start parameter for a next API call
        """
        if (
            fetch_start := self.catalog_handler.get_latest_api_entry(
                source_pipeline_name=self.pipeline_name,
                source_job_name=self.name,
                select=select_statement,
            )
        ) is not None:
            return fetch_start[0]
        self.logger.info(
            f"No fetch start entry found in the API catalog for {self.domain_api_name} / {self.method_name}. "
            f"'{self.default_fetch_start}' will be used."
        )
        return self.default_fetch_start

    @staticmethod
    def _get_next_reference(response: Response) -> str | None:
        """
        Extracts the URL of the next page from a paginated API response.

        Args:
            response: Response - The Response object containing the paginated data.

        Returns:
            The URL of the next page, or None if no next page is available.
        """
        # The next page is most likely stored at the end of the list, so we start the search from the end
        for val in reversed(response.json()["_metadata"]["references"]):
            if val["rel"] == "next":
                return val["href"]
        return

    @property
    def default_query_parameters(self) -> dict:
        """
        The LivePerson API methods requires a parameter that describes the originator of the call
        """
        return {
            "source": "N26_Baku",
        }

    @staticmethod
    def get_curr_timestamp() -> int:
        """
        This method returns current timestamp in millisecond
        """
        return int(datetime.now(UTC).timestamp() * 1000)

    @staticmethod
    def _get_request_metadata(url: str, response: Response, decode_request_body: bool = False) -> dict:
        """
        This method prepares requests metadata for future write to the baku API catalog
        """
        return {
            "request.url": url,
            "request.body": json.loads(response.request.body) if decode_request_body else response.request.body,
            "request.headers": response.request.headers,
            "response.body": None,
            "response.headers": response.headers,
            "metadata": {"num_requests": 1},
        }

    @cached_property
    def batch_id(self) -> str:
        return str(uuid4())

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
    def live_person_handler(self) -> LivePersonHandler:
        handler = self.secrets_handler.get_service(self.source, self.env_config)
        assert isinstance(handler, LivePersonHandler)
        handler.logger = self.logger
        return handler

    @cached_property
    def destination_handler(self) -> AWSS3Handler:
        handler = self.secrets_handler.get_service(self.destination, self.env_config, mode="write")
        assert isinstance(handler, AWSS3Handler)
        return handler

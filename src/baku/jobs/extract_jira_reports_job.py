"""
Job that uses JIRA's APIs to download reports.

The API works asynchronously and requires a basic HTTP authentication, to generate the reports.

@see: https://jira.readthedocs.io/en/master/examples.html
"""

# Python Standard Library
import csv
import uuid
from collections.abc import Generator
from datetime import date, datetime
from typing import AnyStr

# Baku Dependencies
from baku import exceptions
from baku.handlers.catalog import CatalogHandler
from baku.handlers.jira import JiraHandler
from baku.handlers.storage import AWSS3Handler
from baku.jobs import JobInterface
from baku.utils import retry


class ExtractJiraReportsJob(JobInterface):
    """Extract Jira reports from Jira API."""

    type = "extract-jira-reports-job"
    schema = {
        "$id": "extract-jira-reports-job",
        "properties": {
            "job_type": {
                "const": "ExtractJiraReportsJob",
                "description": "Job type identifier, must be 'ExtractJiraReportsJob'",
            },
            "depends_on": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of job names that must complete successfully before this job runs",
            },
            "source": {
                "type": "object",
                "description": "Jira API source configuration",
                "properties": {
                    "type": {
                        "type": "string",
                        "description": "Type of source connection",
                    },
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured Jira service",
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
                        "description": "Type of destination connection",
                    },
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
                        "properties": {
                            "report_type": {
                                "type": "string",
                                "description": "Type of Jira report to extract (e.g., jira_projects.all_resources)",
                            },
                            "timestamp_field_name": {
                                "type": "string",
                                "description": "Name of timestamp field for tracking (e.g., snapshot_time)",
                            },
                            "projects": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "List of Jira project keys to extract",
                            },
                            "extract_fields": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "List of Jira field names to extract from issues",
                            },
                            "valid_updates": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "List of approved changelog fields to store",
                            },
                            "max_issues_per_page": {
                                "type": "integer",
                                "description": "Maximum number of issues per API page",
                                "default": 100,
                            },
                            "max_retry": {
                                "type": "integer",
                                "description": "Maximum number of retries on error",
                                "default": 30,
                            },
                            "error_retry_timeout_in_seconds": {
                                "type": "integer",
                                "description": "Seconds to wait between retries on error",
                                "default": 5,
                            },
                            "empty_retry_timeout_in_seconds": {
                                "type": "integer",
                                "description": "Seconds to wait before skipping empty batches",
                                "default": 10800,
                            },
                        },
                        "required": [
                            "report_type",
                            "timestamp_field_name",
                            "projects",
                            "extract_fields",
                            "valid_updates",
                        ],
                    },
                    "output": {
                        "type": "object",
                        "properties": {
                            "format": {"type": "string", "const": "csv"},
                            "delimiter": {"type": "string"},
                            "quotechar": {"type": "string"},
                            "header": {"type": "boolean"},
                            "encoding": {"type": "string"},
                            "compression": {"type": "string", "enum": ["gzip"]},
                            "data_level": {"type": "string"},
                        },
                        "required": ["format", "delimiter", "quotechar", "header", "encoding", "data_level"],
                    },
                },
                "required": ["input", "output"],
            },
        },
        "required": ["job_type", "depends_on", "source", "destination", "params"],
    }

    """
    S3 path: <bucket>/baku/<pipeline_name>/<job_name>/<data_level>/
                    <report_type>/<import_date>/<resource>.json.gz
    Example job:
    --------------
    source:
      type: service
      service_name: jira_api
    destination:
      type: service
      service_name: baku_s3
    params:
      input:
        report_type: jira_projects.all_resources
        timestamp_field_name: snapshot_time
        projects:
          - DBA
          - DWH
        extract_fields:
          - issuetype
          - priority
          - reporter
          - created
          - assignee
          - status
          - customfield_10008 # epic link (custom specific to n26)
          - statuscategorychangedate
          - updated
          - duedate
          - timeestimate
          - timeoriginalestimate
          - customfield_10005 # story points (custom specific to n26)
          - customfield_14952 # Team. (custom specific to n26 SPICES)
        valid_updates: # only store values for "approved" fields from the changelog,
                       #  we do not want to have descriptions etc. in the DWH.
          - Link
          - status
          - Fix Version
          - priority
          - Rank
          - resolution
          - Component
          - Sprint
          - Story Points
          - Version
          - project
        max_issues_per_page: 100
        max_retry: 30
        error_retry_timeout_in_seconds: 5
        empty_retry_timeout_in_seconds: 10800
      output:
        format: csv
        delimiter: ","
        quotechar: '"'
        header: false
        encoding: utf8
        compression: gzip,
        data_level: level_3
    """

    _catalog_handler = None
    _jira_handler = None
    _s3_handler = None

    def _parse_input(self):
        self.destination = self.params["destination"]["service_name"]
        self.source = self.params["source"]["service_name"]

        # input params
        self.input_params = self.params["params"]["input"]
        self.report_type = self.input_params["report_type"]
        self.projects = self.input_params["projects"]
        self.extract_fields = self.input_params["extract_fields"]
        self.valid_updates = self.input_params["valid_updates"]
        self.timestamp_field_name = self.input_params["timestamp_field_name"]
        self.max_issues_per_page = self.input_params.get("max_issues_per_page", 100)
        self.max_retry = self.input_params.get("max_retry", 30)
        self.error_retry_timeout_in_seconds = self.input_params.get("error_retry_timeout_in_seconds", 5)
        self.empty_retry_timeout_in_seconds = self.input_params.get("empty_retry_timeout_in_seconds", 10800)

        # output params
        self.output_config = self.params["params"]["output"]
        self.data_level = self.output_config["data_level"]

    @retry()
    def _run(self):
        # get snapshot time
        self.snapshot_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S%z")
        file_suffix = self.snapshot_time.replace(" ", "T")

        # project issues
        self.logger.info(f"Extracting issues for projects: {','.join(self.projects)}")
        try:
            (issues, fix_versions, labels, component_mapping, issue_links, changelog_history) = self._get_issues()
        except Exception as err:
            self.logger.error(f"Failed to extract issues from Jira: {err}")
            raise exceptions.BakuError(f"Failed to extract issue from Jira: {err}") from err

        # project resources
        self.logger.info(
            "Extracting other related resources like: different project versions, different project components"
        )
        project_overviews = {
            "jira_projects": self.jira_handler.get_projects_details(projects=self.projects),
            "jira_project_versions": self.jira_handler.get_project_versions(projects=self.projects),
            "jira_project_components": self.jira_handler.get_project_components(projects=self.projects),
            "jira_issues": issues,
            "jira_issue_version_mappings": fix_versions,
            "jira_issue_label_mappings": labels,
            "jira_issue_component_mappings": component_mapping,
            "jira_issue_links": issue_links,
            "jira_issue_change_logs": changelog_history,
        }

        # write project versions and components
        batch_id = self._get_batch_id()
        for _resource, _generator_obj in project_overviews.items():
            try:
                output_path = self._get_path(self.s3_handler.bucket_name, "_".join([_resource, file_suffix]))
                latest_timestamp, num_records = self._write(
                    storage_handler=self.s3_handler,
                    csv_reader=_generator_obj,
                    output_file_name=output_path,
                    fields=[],
                    csv_delimiter=self.output_config["delimiter"],
                    quotechar=self.output_config["quotechar"],
                    header=self.output_config["header"],
                    encoding=self.output_config["encoding"],
                    fetch_column="",
                    latest_timestamp=self.snapshot_time,
                    batch_id=batch_id,
                )
                self._update_event_info(resource=_resource, current_run=latest_timestamp, num_records=num_records)
                self._write_to_catalog(
                    self.catalog_handler,
                    self.s3_handler,
                    output_path,
                    self.snapshot_time,
                    num_records,
                    batch_id,
                    _resource,
                )
            except Exception as err:
                raise exceptions.BakuError(
                    f"Failed to write Jira project versions and components for '{_resource}': {err}"
                ) from err

        self._update_metrics(
            stats=[
                {
                    "no_of_issues": sum(1 for _ in filter(None.__ne__, issues)),
                    "no_of_fix_versions": sum(1 for _ in filter(None.__ne__, fix_versions)),
                    "no_of_labels": sum(1 for _ in filter(None.__ne__, labels)),
                    "no_of_component_mappings": sum(1 for _ in filter(None.__ne__, component_mapping)),
                    "no_of_issue_links": sum(1 for _ in filter(None.__ne__, issue_links)),
                    "no_of_changelog_history": sum(1 for _ in filter(None.__ne__, changelog_history)),
                }
            ]
        )

    @property
    def catalog_handler(self) -> CatalogHandler:
        if self._catalog_handler is None:
            self._catalog_handler = self._get_catalog_handler()
        return self._catalog_handler

    @property
    def jira_handler(self) -> JiraHandler:
        if self._jira_handler is None:
            self._jira_handler = self._get_jira_handler()
        return self._jira_handler

    @property
    def s3_handler(self) -> AWSS3Handler:
        if self._s3_handler is None:
            self._s3_handler = self._get_s3_handler()
        return self._s3_handler

    def _get_issues(self) -> tuple:
        """Get all issue data related to a project."""
        # fetching the issue data is quite slow. would be good benchmark what
        # exactly the bottleneck is, and if it can be fixed.
        issues = []
        fix_versions = []
        labels = []
        component_mapping = []
        issue_links = []
        changelog_history = []
        current_page = 0
        page_size = self.max_issues_per_page
        n = page_size
        while n == page_size:
            self._update_event_info(current_page=current_page + 1)
            (
                n,
                issue_data,
                version_data,
                label_data,
                component_data,
                link_data,
                log_data,
            ) = self.jira_handler.fetch_issue_details(
                self.projects, self.extract_fields, self.valid_updates, current_page, page_size
            )
            issues.extend(issue_data)
            fix_versions.extend(version_data)
            labels.extend(label_data)
            component_mapping.extend(component_data)
            issue_links.extend(link_data)
            changelog_history.extend(log_data)
            current_page += 1
        return issues, fix_versions, labels, component_mapping, issue_links, changelog_history

    def _get_jira_handler(self) -> JiraHandler:
        handler = self.secrets_handler.get_service(self.source, self.env_config)
        handler.logger = self.logger
        return handler

    def _get_s3_handler(self) -> AWSS3Handler:
        return self.secrets_handler.get_service(self.destination, self.env_config, mode="write")

    def _get_catalog_handler(self) -> CatalogHandler:
        """Build a wrapper around the default catalog handler."""
        return CatalogHandler(
            self.env_config,
            self.metadata_handler,
            self.pipeline_name,
            self.pipeline_id,
            self.pipeline_lock_key,
            self.name,
            self.id,
        )

    # generics --------------------------------------------------------------
    def _write(
        self,
        storage_handler: AWSS3Handler,
        csv_reader: Generator | list,
        output_file_name: str,
        fields: list[AnyStr],
        csv_delimiter: str,
        quotechar: str,
        header: bool,
        encoding: str,
        fetch_column: str,
        batch_id: str,
        latest_timestamp: str,
        quoting=csv.QUOTE_ALL,
    ):
        with storage_handler.open(uri=output_file_name, mode="w") as fout:
            num_records = 0
            csv_writer = csv.writer(fout, delimiter=csv_delimiter, quotechar=quotechar, quoting=quoting)

            for record in csv_reader:
                record.extend([batch_id])
                csv_writer.writerow(record)
                num_records += 1

        return latest_timestamp, num_records

    def _write_to_catalog(
        self,
        catalog_handler,
        s3_handler,
        path,
        latest_timestamp,
        num_records,
        batch_id,
        label,
    ):
        # write catalog entry here
        catalog_handler.write_catalog_entry(
            source_metadata={
                "catalog_type": "API",
                "url": "",
                "query": "",
                "request_body": "",
                "response_body": "",
                "request_headers": "",
                "response_headers": "",
                "metadata": {
                    "latest_timestamp": latest_timestamp,
                    "num_records": num_records,
                },
            },
            source_ids=None,
            destination_metadata={
                "catalog_type": "S3",
                "bucket": s3_handler.bucket_name,
                "file_path": path,
                "data_level": self.data_level,
                "batch_id": batch_id,
                "metadata": {
                    "latest_timestamp": latest_timestamp,
                    "num_records": num_records,
                },
            },
            check_pipeline_lock=False,
            label=label,
        )

    def _get_path(self, bucket_name, resource_name):
        return (
            f"s3://{bucket_name}/baku/"
            f"{self.pipeline_name}/{self.name}/"
            f"{self.data_level}/{self.report_type}/{date.today().strftime('%Y-%m-%d')}/"
            f"{resource_name}.csv.gz"
        )

    def _get_batch_id(self) -> str:
        return str(uuid.uuid4())

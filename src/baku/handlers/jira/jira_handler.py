"""Handler for JIRA related export."""

# Python Standard Library
import logging
import uuid
from collections import defaultdict
from collections.abc import Generator
from datetime import datetime
from functools import lru_cache
from typing import Any

# Third Party Dependencies
import jira

# Baku Dependencies
from baku.exceptions import JiraApiError
from baku.utils import retry


class JiraHandler:
    """Handle Jira related issues."""

    driver = "Jira"

    def __init__(
        self,
        platform_user: str,
        api_token: str,
        host: str = "https://number26-jira.atlassian.net",
    ):
        """
        Initialize JiraHandler class.

        Args:
        ----
            platform_user (str): jira user (permission will be used to extract jira reports)
            api_token (str): api token for the above mentioned user
            host (str): Jira server URL
        Kwargs:

        """
        # Ensure host has https:// prefix
        if not host.startswith(("https://", "http://")):
            host = f"https://{host}"
        self.host = host.rstrip("/") + "/"

        # initialize jira api
        self.platform_user = platform_user
        self.api_token = api_token

        # initialize logging
        self.logger = logging.getLogger(__name__)
        # to anonymize users
        self.users = defaultdict(uuid.uuid4)
        # snapshot time
        self.snapshot_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S%z")
        # lazy loading jira client
        self._client = None

    @property
    def client(self):
        """Initialize jira client."""
        if self._client is None:
            self._client = self.get_jira_client()
        return self._client

    @retry(
        retries=3,
        delay=3,
        jitter=(0, 5),
        exponential_backoff=True,
        exceptions_to_handle=JiraApiError,
    )
    def get_jira_client(self):
        try:
            return jira.JIRA(server=self.host, basic_auth=(self.platform_user, self.api_token))
        except jira.exceptions.JIRAError as exc:
            raise JiraApiError(exc, "Error occurred while authenticating to JIRA API") from exc

    @retry(
        retries=3,
        delay=3,
        jitter=(0, 5),
        exponential_backoff=True,
        exceptions_to_handle=JiraApiError,
    )
    @lru_cache(64)  # noqa: B019
    def invoke_client_method(self, method_name, *args, **kwargs) -> Any:
        try:
            return getattr(self.client, method_name)(*args, **kwargs)
        except jira.exceptions.JIRAError as err:
            # TODO check if its a valid limitation.
            if err.status_code == 404:
                self.logger.debug("Item is not reachable: %s", err)
                return None
            raise JiraApiError(
                err, f"Error occurred while invoking a jira.client.{method_name} with args={args}, kwargs={kwargs}"
            ) from err

    def get_project_versions(self, projects: list[str]) -> Generator:
        """
        Get project versions.

        Parameters
        ----------
            projects (List[str]):
                jira project names as list of strings

        Yields
        ------
        list[object]:
            - snapshot_time: timestamp of extraction
            - version.id: auto generated version id
            - version.name: alphanumeric version name
            - version.projectId: project id of the version
            - version.startDate: start date of the version
            - version.releaseDate: release date of the version
            - version.released: boolean value if project was released or not

        """
        for project in projects:
            versions = self.invoke_client_method("project_versions", project)
            for version in versions:
                yield [
                    self.snapshot_time,
                    version.id,
                    version.name,
                    version.projectId,
                    self._fetch_attr(version, "startDate"),
                    self._fetch_attr(version, "releaseDate"),
                    self._fetch_attr(version, "released"),
                ]

    def get_project_components(self, projects: list[str]) -> Generator:
        """
        Get project components.

        Parameters
        ----------
            projects (List[str]):
                jira project names as list of strings

        Yields
        ------
        list[str]:
            - snapshot_time: timestamp of extraction
            - component.id: auto generated component id
            - component.name: alphanumeric component name
            - component.projectId: project id of the component

        """
        for project in projects:
            components = self.invoke_client_method("project_components", project)
            for component in components:
                yield [self.snapshot_time, component.id, component.name, component.projectId]

    def get_projects_details(self, projects: list[str]) -> Generator:
        """
        Extract all project infos.

        Parameters
        ----------
            projects (List[str]):
                jira project names as list of strings

        Yields
        ------
        list[str]:
            - snapshot_time: timestamp of extraction
            - project.id: auto generated project id
            - project.key: alphanumeric project key
            - project.name: name of the project
            - project.projectTypeKey: type of the project

        """
        for project_key in projects:
            project = self.invoke_client_method("project", project_key)
            yield [
                self.snapshot_time,
                project.id,
                project.key,
                project.name,
                project.projectTypeKey,
            ]

    def get_issues(self, projects: list[str], **kwargs) -> Generator:
        """
        Search and extract issue related details.

        Parameters
        ----------
            projects (List[str]):
                jira project names as list of strings

        Yields
        ------
        issue (jira.resources.issue): jira issue

        """
        current_page = kwargs.get("current_page", 0)
        page_size = kwargs.get("page_size", 100)
        query = " OR ".join([f"project = '{p}'" for p in projects])

        yield from self.invoke_client_method(
            "search_issues",
            query,
            expand="changelog",
            maxResults=page_size,
            startAt=current_page * page_size,
        )

    def _get_issue_link_details(self, link: str) -> tuple[str, str, str]:
        """
        Search and extract issue's link type, inwards and outwards ids.

        Parameters
        ----------
            link (str):
                jira issue link

        Yields
        ------
        issue (jira.resources.issue): jira issue

        """
        link_obj = self.invoke_client_method("issue_link", link)
        inward = self.invoke_client_method("issue", link_obj.inwardIssue)
        outward = self.invoke_client_method("issue", link_obj.outwardIssue)
        return link_obj.type, inward.id, outward.id

    def _fetch_attr(self, obj, attr) -> str:
        """Fetch attributes for different fields. Some boards have different fields,
        so always need to check if fields exist.
        """

        if hasattr(obj, attr):
            val = getattr(obj, attr)
            if attr in ("reporter", "assignee", "author"):
                # replace plaintext user names with unique ids.
                val = self.users[str(val)]
            return val
        return ""

    def fetch_issue_details(self, projects, extract_fields, valid_updates, current_page, page_size):  # noqa [C901]
        """
        Fetch issue details.

        Args:
        ----
            current_page (int): verbose.
            page_size (int): verbose.

        Returns
        -------
            tuple: issue details

        """
        # preparing different files for the final output
        issue_csv = []
        fix_version_mapping_csv = []
        label_mapping_csv = []
        component_mapping_csv = []
        issue_link_csv = []
        changelog_history_csv = []
        issue_count = 0

        for issue in self.get_issues(projects=projects, current_page=current_page, page_size=page_size):
            issue_project_id = issue.fields.project.id
            issue_id = issue.id
            issue_name = issue.key
            issue_data = [self.snapshot_time, issue_project_id, issue_id, issue_name]
            issue_count += 1

            # fields with a 1:1 mapping, we can add them directly to the issue data.
            for field in extract_fields:
                try:
                    value = self._fetch_attr(issue.fields, field)
                    if field in ("created", "statuscategorychangedate", "updated"):
                        ts = datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%f%z")
                        issue_data.append(ts.strftime("%Y-%m-%d %H:%M:%S%z"))
                    # get sprint names from ResourcePropertyHolder
                    elif field in ["customfield_10007", "fixVersions", "versions"] and value:
                        object_values = self._get_resource_props(value)
                        issue_data.append(object_values)
                    # get jira id from jira task/subtask/epic name
                    elif field == "customfield_10008" and value:
                        epic_id = self._issue_name_to_id(value)
                        issue_data.append(epic_id)
                    else:
                        issue_data.append(str(value))
                except Exception as err:
                    self.logger.debug("Error handled: %s", err)
                    issue_data.append("")

            issue_csv.append(issue_data)

            # issues have several 1:n mappings for versions, labels etc. - store them in separate mappings.
            if hasattr(issue.fields, "fixVersions"):
                for fv in issue.fields.fixVersions:
                    fix_version_mapping_csv.append([self.snapshot_time, issue_project_id, issue_id, fv.id])

            if hasattr(issue.fields, "labels"):
                for label in issue.fields.labels:
                    label_mapping_csv.append([self.snapshot_time, issue_project_id, issue_id, label])

            if hasattr(issue.fields, "components"):
                for component in issue.fields.components:
                    component_mapping_csv.append(
                        [
                            self.snapshot_time,
                            issue_project_id,
                            issue_id,
                            component.id,
                            component.name,
                        ]
                    )

            if hasattr(issue.fields, "issuelinks"):
                for link in issue.fields.issuelinks:
                    link_obj_type, inward_id, outward_id = self._get_issue_link_details(link)
                    issue_link_csv.append([self.snapshot_time, link_obj_type, inward_id, outward_id])

            # changelog is an EAV model with changes for all fields.
            if hasattr(issue.changelog, "histories"):
                for hist in issue.changelog.histories:
                    for item in hist.items:
                        event = self._transform_item(item, valid_updates)
                        changelog_history_csv.append(
                            [
                                self.snapshot_time,
                                issue_project_id,
                                issue_id,
                                datetime.strptime(hist.created, "%Y-%m-%dT%H:%M:%S.%f%z").strftime(
                                    "%Y-%m-%d %H:%M:%S%z"
                                ),
                                self.users[f"{hist.author}"],
                                event["field"],
                                event["from_value"],
                                event["to_value"],
                            ]
                        )

        return (
            issue_count,
            issue_csv,
            fix_version_mapping_csv,
            label_mapping_csv,
            component_mapping_csv,
            issue_link_csv,
            changelog_history_csv,
        )

    def _transform_item(self, item, valid_updates) -> dict:
        """Postprocess attributes depending on final field type."""

        result = {"field": item.field}
        if item.field == "assignee":
            result["from_value"] = self.users[f"{item.fromString}"]
            result["to_value"] = self.users[f"{item.toString}"]
        elif item.field == "Epic Link":
            result["from_value"] = self._issue_name_to_id(item.fromString)
            result["to_value"] = self._issue_name_to_id(item.toString)
        elif item.field not in valid_updates:
            result["from_value"] = "Value not stored in the DWH"
            result["to_value"] = "Value not stored in the DWH"
        else:
            result["from_value"] = str(item.fromString)
            result["to_value"] = str(item.toString)
        return result

    def _issue_name_to_id(self, issue_name) -> str:
        """
        Find issue_id from issue_name e.g. if 'DATA-9953'; is the issue_name and issue.id can be a 6 digit integer.
        """
        result = ""
        try:
            # Check to prevent a redundant http call
            if issue_name in {"", None}:
                raise jira.exceptions.JIRAError(f"Jira Issue with issue_name={issue_name} doesn't exist", 404)
            issue = self.invoke_client_method("issue", issue_name)
            result = issue.id if hasattr(issue, "id") and issue.id else ""
        except (jira.exceptions.JIRAError, JiraApiError) as err:
            if err.status_code == 429:
                raise JiraApiError(err, f"JIRA Error occurred while fetching issue '{issue_name}'") from err
            self.logger.debug("Error handled: %s", err)
        return result

    def _get_resource_props(self, objects) -> str:
        """Find values from jira.resources.PropertyHolder."""
        values = []
        try:
            for value in objects:
                values.append(value.name)
        except jira.exceptions.JIRAError as err:
            self.logger.debug("Error handled: %s", err)
        return str(values)

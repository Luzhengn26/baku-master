# Python Standard Library
from logging import Logger

# Baku Dependencies
from api.logger import get_logger
from automation.generators.permissions_management import Checker, PermissionManagementPipeline
from automation.handlers.github import GithubRepo
from automation.handlers.redshift import IdentityType, Redshift
from automation.handlers.redshift.exceptions import IdentityNotDefinedInRedshift
from automation.workflows.exceptions import NonDefinedIdentityHasAlreadyPermissions
from automation.workflows.interfaces import AbstractWorkflow
from automation.workflows.utils import get_pull_request_description

automation_logger = get_logger("app")


class GrantPermissionToIdentityWorkflow(AbstractWorkflow):
    """
    Workflow related to the process of granting permission to access specific objects
        to a specific identity
    When we grant permission we need to:
    1. Define which objects are actually eligbile to be granted
    2. Add them to the necessary permission pipeline yaml file
    3. Render the permission pipeline yaml file
    4. Create a PR in Baku for it all
    """

    def __init__(
        self,
        related_jira_ticket: str,
        identity_name: str,
        requested_objects: list[str],
        permission_pipeline_generator: PermissionManagementPipeline,
        baku_repo: GithubRepo,
        redshift: Redshift,
        identity_type: IdentityType,
        bypass_checks: bool,
        requester_email: str | None = None,
        logger: Logger = automation_logger,
    ):
        super().__init__(logger)

        self.related_jira_ticket = related_jira_ticket

        self.identity_name = identity_name
        self.requested_objects = requested_objects

        self.permission_pipeline_generator = permission_pipeline_generator
        self.baku_repo = baku_repo

        self.redshift = redshift
        self.identity_type = identity_type

        self.bypass_checks = bypass_checks
        self.requester_email = requester_email

        self.checker = Checker(
            self.requested_objects,
            self.identity_name,
            self.permission_pipeline_generator,
            self.logger,
        )

    def needs_to_run(self) -> bool:
        """
        Returns True if there is ground to grant permission to at least one object,
            False otherwise
        """
        if not self.redshift.identity_exists(identity_name=self.identity_name, identity_type=self.identity_type):
            raise IdentityNotDefinedInRedshift(f"{self.identity_name} is not defined in Redshift")

        if not self.permission_pipeline_generator.identity_is_defined(
            identity_name=self.identity_name
        ) and self.redshift.identity_has_non_trivial_permissions(
            identity_name=self.identity_name, identity_type=self.identity_type
        ):
            raise NonDefinedIdentityHasAlreadyPermissions(
                f"{self.identity_name} is not defined in the permission pipeline, "
                "but already has non-trivial permissions in Redshift"
            )

        self.checker.run_grant_permissions_checks()

        # Point being, we can proceed if at least one object passed all the checks, or we are bypassing checks
        return self.checker.at_least_one_requested_object_passed_all_the_checks or self.bypass_checks

    def run(self) -> str:

        if not self.permission_pipeline_generator.identity_is_defined(identity_name=self.identity_name):
            self.permission_pipeline_generator.add_identity(
                identity_name=self.identity_name, identity_type=self.identity_type
            )

        for requested_object in self.checker.requested_objects:
            if self.checker.has_passed_every_check(requested_object) or self.bypass_checks:
                self.permission_pipeline_generator.add_permission_to_identity_for_object(
                    self.identity_name, requested_object
                )

        self.permission_pipeline_generator.dump()

        pr_data = self.baku_repo.create_pull_request(
            title=(f"[{self.related_jira_ticket}] Grant new permissions to {self.identity_name}"),
            pull_request_description=get_pull_request_description(
                template_filename=(
                    "grant_permissions_to_identity_bypassed.md.jinja2"
                    if self.bypass_checks
                    else "grant_permissions_to_identity.md.jinja2"
                ),
                requester_email=self.requester_email,
                results=self.checker.results,
            ),
            commit_message=(f"[{self.related_jira_ticket}] Grant new permissions to {self.identity_name}"),
            head_branch_name=(f"{self.related_jira_ticket}-grant-{self.identity_name}"),
        )

        return f"Please follow the link to review the Pull Request: {pr_data['html_url']}"

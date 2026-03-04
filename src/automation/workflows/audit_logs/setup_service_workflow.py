# Python Standard Library
from logging import Logger

# Baku Dependencies
from api.logger import get_logger
from automation.generators.audit_logs import ConfigGenerator
from automation.handlers.github import GithubRepo
from automation.workflows.interfaces import AbstractWorkflow
from automation.workflows.utils import get_pull_request_description

automation_logger = get_logger("api")


class SetupServiceWorkflow(AbstractWorkflow):
    """
    Workflow that will setup any new Audit Logs service by adding:
    1. the resource vault paths in Terraform
    2. the k8 credentials and service configs in Baku

    It's deliberately coupled with the Audit Logs as at the time of this refactoring there are no
        obvious other types of services/"thing"/"stuff" that may need to be setup.

    Salesforce, GoogleSheet, S3, all of these have already been setup and do not need anything else
        on our side to set them up
    """

    def __init__(
        self,
        database_name: str,
        baku_repo: GithubRepo,
        related_jira_ticket: str,
        requester_email: str,
        pipeline_owner_email: str | None = None,
        logger: Logger = automation_logger,
    ):
        super().__init__(logger)

        self.related_jira_ticket = related_jira_ticket
        self.requester_email = requester_email
        self.pipeline_owner_email = pipeline_owner_email

        self.baku_repo = baku_repo
        self.deployments_repo = GithubRepo("deployments", logger)
        self.deployments_repo.clone()

        self.terraform_repo = GithubRepo("terraform", logger)
        self.terraform_repo.clone()

        self.database_name = database_name

        self.audit_logs_config_generator = ConfigGenerator(
            baku_root_path=self.baku_repo.repo_path,
            deployments_root_path=self.deployments_repo.repo_path,
            microservice=self.database_name,
            terraform_root_path=self.terraform_repo.repo_path,
            logger=self.logger,
        )

    def needs_to_run(self) -> bool:
        """
        Returns True if the service has not been set up, False otherwise
        """
        self.logger.info(f"Checking if we need to run SetupServiceWorkflow for {self.database_name}")

        workflow_needs_to_run = not self.audit_logs_config_generator.service_config_complete()

        self.logger.info(f"{'We' if workflow_needs_to_run else 'No'} need to run {type(self).__name__}")

        return workflow_needs_to_run

    def run(self) -> str:

        self.logger.info(f"SetupServiceWorkflow is now running for {self.database_name}!")

        self.audit_logs_config_generator.add_credentials_to_deployments_k8s_files()

        deployments_pr = self.deployments_repo.create_pull_request(
            title=f"[{self.related_jira_ticket}] Add `baku` credentials for database {self.database_name}",  # noqa: B950
            pull_request_description=get_pull_request_description(
                template_filename="deployments_pull_request_description_template.md.jinja2",
                related_jira_ticket=self.related_jira_ticket,
                source_name=self.database_name,
            ),
            commit_message=f"[{self.related_jira_ticket}] - Adding credentials for database {self.database_name}",  # noqa: B950
            head_branch_name=f"{self.related_jira_ticket}-credentials-for-{self.database_name}",
        )

        self.audit_logs_config_generator.add_credentials_to_baku_k8s_files()

        self.audit_logs_config_generator.add_service_db_config()

        baku_pr = self.baku_repo.create_pull_request(
            title=f"[{self.related_jira_ticket}] Set up {self.database_name}",  # noqa: B950
            pull_request_description=get_pull_request_description(
                template_filename="baku_setup_service_pull_request_description.md.jinja2",
                database_name=self.database_name,
                deployments_pr_link=deployments_pr["html_url"],
            ),
            commit_message=f"[{self.related_jira_ticket}] - Setting up {self.database_name}",
            head_branch_name=f"{self.related_jira_ticket}-setting-up-{self.database_name}",
        )

        return f"Database is not setup! Please make sure the following PRs are deployed before creating pipelines: {' and '.join([pr['html_url'] for pr in (baku_pr, deployments_pr) if pr])}"  # noqa: B950

# Python Standard Library
from logging import Logger

# Baku Dependencies
from api.logger import get_logger
from automation.generators import AbstractPipelineGenerator
from automation.generators.exceptions import DataSourceMissingTable
from automation.handlers.github import GithubRepo
from automation.workflows.interfaces import AbstractWorkflow
from automation.workflows.utils import get_pull_request_description

automation_logger = get_logger("api")


class CreatePipelineWorkflow(AbstractWorkflow):
    """
    Pipeline-generator-agnostic workflow that manages the workflow related to the creation of new pipwlines.
    When we create a pipeline we need to:
    1. Create the associated folder
    2. Render the pipeline yaml file
    3. Render the table DDL sql.jinja2 file
    4. If necessary, render the potential view(s) DDL sql.jinja2 file(s)
    5. Create a PR in Baku for it all
    """

    def __init__(
        self,
        related_jira_ticket: str,
        requester_email: str,
        pipeline_generator: AbstractPipelineGenerator,
        baku_repo: GithubRepo,
        logger: Logger = automation_logger,
    ):
        super().__init__(logger)

        self.related_jira_ticket = related_jira_ticket
        self.requester_email = requester_email

        self.baku_repo = baku_repo
        self.pipeline_generator = pipeline_generator

    def needs_to_run(self) -> bool:
        """
        Returns True if the pipeline does not exists, False otherwise
        """
        self.logger.info(
            f"Checking if we need to run {type(self).__name__} for {self.pipeline_generator.data_source.source_object_name}"
        )

        workflow_needs_to_run = not self.pipeline_generator.pipeline_exists()

        self.logger.info(f"{'We' if workflow_needs_to_run else 'No'} need to run {type(self).__name__}")

        return workflow_needs_to_run

    def run(self) -> str:

        if not self.pipeline_generator.source_exists():
            raise DataSourceMissingTable("Could not find the requested source table")

        self.logger.info(
            f"CreatePipelineWorkflow is now running for {self.pipeline_generator.data_source.source_object_name}"
        )

        self.pipeline_generator.create_pipeline_folder()

        self.pipeline_generator.render_table()

        self.pipeline_generator.render_views()

        # Why we render the pipeline as the final step?
        # The automation has different logic in place to get the complete list of columns,
        #   depending on whether we are talking about a pipeline creation, or schema evolution.
        # A simple way to figure out which one is needed is to check if the pipeline exists.
        # If we first create the pipeline, then the following steps will, erroneously,
        #   believe that it needs to apply the "schema evolution" logic in the elaboration
        #  of the complete list of colums
        self.pipeline_generator.render_pipeline()

        self.pipeline_generator.render_docs()

        pr_data = self.baku_repo.create_pull_request(
            title=(
                f"[{self.related_jira_ticket}] New pipeline for "
                f"{self.pipeline_generator.data_source.source_object_name}"
            ),
            pull_request_description=get_pull_request_description(
                template_filename="create_pipeline.md.jinja2",
                generator_type=self.pipeline_generator.type,
                pipeline_name=self.pipeline_generator.pipeline_name,
                owner=self.pipeline_generator.pipeline_owner_email,
                requester_email=self.requester_email,
            ),
            commit_message=(
                f"[{self.related_jira_ticket}] New pipeline for "
                f"{self.pipeline_generator.data_source.source_object_name}"
            ),
            head_branch_name=(f"{self.related_jira_ticket}-{self.pipeline_generator.data_source.source_object_name}"),
        )

        return f"Please follow the link to review the Pull Request and deploy the pipeline: {pr_data['html_url']}"

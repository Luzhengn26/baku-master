# Python Standard Library
from logging import Logger

# Baku Dependencies
from api.logger import get_logger
from automation.generators import AbstractPipelineGenerator
from automation.handlers.github import GithubRepo
from automation.workflows.interfaces import AbstractWorkflow
from automation.workflows.utils import get_pull_request_description

automation_logger = get_logger("api")


class PerformSchemaEvolutionWorkflow(AbstractWorkflow):
    """
    Pipeline-generator-agnostic workflow that manages the workflow related to the schema evolution for existing pipelines.
    When we perform schema evolution for a pipeline we need to:
    1. Create the new objects with the new schema by:
        a. Creating a new set of jobs
        b. Creating a new table DDL file
        c. Create a PR in Baku for it all
    2. (Once backfilled) Remove anything related to the old object by:
        a. Remove the old set of jobs
        b. Point the views to the new object
        c. Remove old table DDLs
        d. Create a PR in Baku for it all
    """

    def __init__(
        self,
        related_jira_ticket: str,
        pipeline_generator: AbstractPipelineGenerator,
        baku_repo: GithubRepo,
        requester_email: str | None = None,
        logger: Logger = automation_logger,
    ):

        super().__init__(logger)

        self.related_jira_ticket = related_jira_ticket
        self.requester_email = requester_email

        self.baku_repo = baku_repo
        self.pipeline_generator = pipeline_generator

    def needs_to_run(self) -> bool:
        """
        Returns True if the pipeline does exists (as we can only perform schema evolution on existing pipelines),
            False otherwise
        """
        self.logger.info(
            f"Checking if we need to run schema evolution process for {self.pipeline_generator.data_source.source_object_name}"
        )
        workflow_needs_to_run = (
            self.pipeline_generator.pipeline_exists() and self.pipeline_generator.schema_has_changed()
        )

        self.logger.info(f"{'We' if workflow_needs_to_run else 'No'} need to run {type(self).__name__}")

        return workflow_needs_to_run

    def run(self) -> str:
        # First PR
        self.logger.info(
            f"PerformSchemaEvolutionWorkflow is now running for {self.pipeline_generator.data_source.source_object_name}"
        )

        self.pipeline_generator.extract_and_overwrite_original_schedule()

        self.pipeline_generator.add_new_set_of_versioned_jobs()

        self.pipeline_generator.render_table()

        self.pipeline_generator.add_new_columns_to_docs()

        first_pr_data = self.baku_repo.create_pull_request(
            title=(
                f"[{self.related_jira_ticket}] First PR - schema evolution for "
                f"{self.pipeline_generator.data_source.source_object_name}"
            ),
            pull_request_description=get_pull_request_description(
                generator_type=self.pipeline_generator.type,
                template_filename="schema_evolution_first_pr.md.jinja2",
                pipeline_name=self.pipeline_generator.pipeline_name,
                owner=self.pipeline_generator.pipeline_owner_email,
                requester_email=self.requester_email,
            ),
            commit_message=(
                f"[{self.related_jira_ticket}] First PR - schema evolution for "
                f"{self.pipeline_generator.data_source.source_object_name}"
            ),
            head_branch_name=(f"{self.related_jira_ticket}-{self.pipeline_generator.data_source.source_object_name}"),
        )

        # Second PR
        self.pipeline_generator.pipeline_specific_adjustments()

        self.pipeline_generator.add_new_columns_to_view()

        self.pipeline_generator.remove_old_set_of_jobs()

        self.pipeline_generator.remove_outdated_jinja_templates()

        self.pipeline_generator.reset_original_pipeline_schedule()

        self.pipeline_generator.dump_yaml_pipeline()

        second_pr_data = self.baku_repo.create_pull_request(
            title=(
                f"[{self.related_jira_ticket}] Second PR - schema evolution for "
                f"{self.pipeline_generator.data_source.source_object_name}"
            ),
            pull_request_description=get_pull_request_description(
                generator_type=self.pipeline_generator.type,
                template_filename="schema_evolution_second_pr_pr.md.jinja2",
                pipeline_name=self.pipeline_generator.pipeline_name,
                owner=self.pipeline_generator.pipeline_owner_email,
                requester_email=self.requester_email,
            ),
            commit_message=(
                f"[{self.related_jira_ticket}] Second PR - schema evolution for "
                f"{self.pipeline_generator.data_source.source_object_name}"
            ),
            head_branch_name=(f"{self.related_jira_ticket}-{self.pipeline_generator.data_source.source_object_name}"),
        )

        return f"""Please follow the link to review the Pull Request and deploy the pipeline: {first_pr_data['html_url']}
Once backfilled, uncomment the non-PII columns in the public view,
and deploy the follwing Pull Request:  {second_pr_data['html_url']}"""

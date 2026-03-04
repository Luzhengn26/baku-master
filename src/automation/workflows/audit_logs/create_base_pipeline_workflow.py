# Baku Dependencies
from automation.generators.audit_logs.exceptions import DataSourceNotAuditLogsCompliant
from automation.workflows import CreatePipelineWorkflow
from automation.workflows.utils import get_pull_request_description


class CreateBasePipelineWorkflow(CreatePipelineWorkflow):
    """
    Audit logs specific workflow that manages the steps related to the creation of a new base pipeline
    When we create a base pipeline we need to:
    1. Create the associated folder
    2. Render the pipeline yaml file
    3. Create a PR in Baku for it all
    """

    def run(self) -> str:

        if not self.pipeline_generator.source_exists():
            raise DataSourceNotAuditLogsCompliant(
                "auditing.audit_log_dml does not exist in requested database"
                " and therefore is not considered audit log compliant!"
            )

        self.logger.info(
            f"CreateBasePipelineWorkflow is now running for {self.pipeline_generator.data_source.source_object_name}"
        )
        self.pipeline_generator.create_pipeline_folder()

        self.pipeline_generator.render_pipeline()

        pr_data = self.baku_repo.create_pull_request(
            title=(
                f"[{self.related_jira_ticket}] New base pipeline for "
                f"{self.pipeline_generator.data_source.source_object_name}"
            ),
            pull_request_description=get_pull_request_description(
                template_filename="create_pipeline.md.jinja2",
                pipeline_name=self.pipeline_generator.pipeline_name,
                owner=self.pipeline_generator.pipeline_owner_email,
                requester_email=self.requester_email,
            ),
            commit_message=(
                f"[{self.related_jira_ticket}] New base pipeline for "
                f"{self.pipeline_generator.data_source.source_object_name}"
            ),
            head_branch_name=(f"{self.related_jira_ticket}-{self.pipeline_generator.data_source.source_object_name}"),
            checkout_to_master_after_pr_creation=True,
        )

        return (
            f"Please follow the link to review the Pull Request and deploy the base pipeline: {pr_data['html_url']} \n"
        )

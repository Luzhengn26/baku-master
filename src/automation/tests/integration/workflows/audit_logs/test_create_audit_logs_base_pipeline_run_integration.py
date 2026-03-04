# Python Standard Library
import tempfile
from collections.abc import Callable
from pathlib import Path
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator
from automation.workflows.audit_logs import CreateBasePipelineWorkflow


@pytest.mark.parametrize(
    "database,source_schema,source_table,requester_email,pipeline_owner_email,related_jira_ticket",
    [
        (
            "test26",
            "auditing",
            "audit_log_dml",
            "requester@requester.requester",
            "owner@owner.owner",
            "ABC-123",
        )
    ],
)
def test_create_audit_logs_base_pipeline_e2e(
    audit_logs_workflows_integration_tests_path,
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: Callable,
    mock_github_repo,
    database: str,
    source_schema: str,
    source_table: str,
    requester_email: str,
    pipeline_owner_email: str,
    related_jira_ticket: str,
):
    """
    If a user wants to create a new pipeline for a new service (that has been setup already),
        the automation must setup in and redirect the creation of the pipeline away form what the user requested,
        and in favor of the creation of the base pipeline.
    This is exactly what we are testing here, as well as the actual files created as the product of this workflow
    """
    with tempfile.TemporaryDirectory(dir=audit_logs_workflows_integration_tests_path) as repo_dir:
        with setup_and_reset_db(
            fixtures_for_setup=["0010_create_auditing_schema.sql", "0011_create_audit_log_dml_table.sql"]
        ):
            # Connect to local db
            with patch(
                "automation.generators.audit_logs.AuditLogsDataSource._get_db_credentials",
                new_callable=PropertyMock,
                return_value=fixtures_db_credentials,
            ) as _:

                mock_github_repo.repo_path = Path(
                    repo_dir,
                    "expectations",
                    "test_create_audit_logs_base_pipeline_e2e",
                )

                # Define the AuditLogsPipelineGenerator
                pipeline_generator = AuditLogsPipelineGenerator(
                    redshift=None,
                    data_source=AuditLogsDataSource(
                        database_name=database,
                        schema_name=source_schema,
                        table_name=source_table,
                    ),
                    pipeline_owner_email=pipeline_owner_email,
                    root_path=mock_github_repo.repo_path,
                )

                # Define the CreateBasePipelineWorkflow with the relevant mocked attributes
                create_audit_logs_base_pipeline_workflow = CreateBasePipelineWorkflow(
                    pipeline_generator=pipeline_generator,
                    baku_repo=mock_github_repo,
                    requester_email=requester_email,
                    related_jira_ticket=related_jira_ticket,
                )

                if create_audit_logs_base_pipeline_workflow.needs_to_run():
                    create_audit_logs_base_pipeline_workflow.run()

                # Check that the pipeline folder has been created
                assert create_audit_logs_base_pipeline_workflow.pipeline_generator.pipeline_folder_path.exists()

                # Make sure that the output base pipeline yaml file is as it is expected
                expected_pipeline_yaml_file_path = Path(
                    Path(__file__).parent,
                    "expectations",
                    "test_create_audit_logs_base_pipeline_e2e",
                    "pipelines",
                    "n26-audit-logs",
                    "test26",
                    "audit-log-dml",
                    "test26-audit-log-dml.yaml",
                )

                with open(expected_pipeline_yaml_file_path, "r", encoding="utf-8") as f:
                    expected_pipeline = yaml.safe_load(f)

                with open(
                    create_audit_logs_base_pipeline_workflow.pipeline_generator.pipeline_yaml_file_path,
                    "r",
                    encoding="utf-8",
                ) as f:
                    output_pipeline = yaml.safe_load(f)

                assert expected_pipeline == output_pipeline

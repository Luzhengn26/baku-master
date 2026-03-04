# Python Standard Library
import filecmp
import tempfile
from collections.abc import Callable
from pathlib import Path
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator
from automation.workflows import CreatePipelineWorkflow


@pytest.mark.parametrize(
    "database, source_file, source_table, requester_email, pipeline_owner_email, related_jira_ticket",
    [
        (
            "test26",
            Path("0001_create_device_table.sql"),
            "device",
            "requester@requester.requester",
            "owner@owner.owner",
            "ABC-123",
        )
    ],
)
def test_create_audit_logs_pipeline_run_files(
    audit_logs_workflows_integration_tests_path,
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: Callable,
    random_schema: str,
    mock_github_repo,
    database: str,
    source_file: Path,
    source_table: str,
    requester_email: str,
    pipeline_owner_email: str,
    related_jira_ticket: str,
):
    with tempfile.TemporaryDirectory(dir=audit_logs_workflows_integration_tests_path) as repo_dir:
        with setup_and_reset_db(fixtures_for_setup=[source_file]):
            # Connect to local db
            with patch(
                "automation.generators.audit_logs.AuditLogsDataSource._get_db_credentials",
                new_callable=PropertyMock,
                return_value=fixtures_db_credentials,
            ) as _:

                mock_github_repo.repo_path = Path(
                    repo_dir,
                    database,
                    source_table,
                )

                # Define the AuditLogsPipelineGenerator
                pipeline_generator = AuditLogsPipelineGenerator(
                    redshift=None,
                    data_source=AuditLogsDataSource(
                        database_name=database,
                        schema_name=random_schema,
                        table_name=source_table,
                    ),
                    pipeline_owner_email=pipeline_owner_email,
                    root_path=repo_dir,
                )

                # Define the CreatePipelineWorkflow with the relevant mocked attributes
                create_audit_logs_workflow = CreatePipelineWorkflow(
                    pipeline_generator=pipeline_generator,
                    baku_repo=mock_github_repo,
                    requester_email=requester_email,
                    related_jira_ticket=related_jira_ticket,
                )

                create_audit_logs_workflow.run()

                # Check that the pipeline folder has been created
                assert create_audit_logs_workflow.pipeline_generator.pipeline_folder_path.exists()

                # Make sure that the output pipeline yaml file is as it is expected
                expected_pipeline_yaml_file_path = Path(
                    Path(__file__).parent,
                    "expectations",
                    "test_create_audit_logs_pipeline_run",
                    "test26",
                    "device",
                    "test26-device.yaml",
                )

                with open(expected_pipeline_yaml_file_path, "r", encoding="utf-8") as f:
                    expected_pipeline = yaml.safe_load(f)

                with open(
                    create_audit_logs_workflow.pipeline_generator.pipeline_yaml_file_path, "r", encoding="utf-8"
                ) as f:
                    output_pipeline = yaml.safe_load(f)

                assert expected_pipeline == output_pipeline

                # Make sure that the output table ddl file is as it is expected
                expected_table_ddl_file_path = Path(
                    Path(__file__).parent,
                    "expectations",
                    "test_create_audit_logs_pipeline_run",
                    "test26",
                    "device",
                    "create_test26_device_table.sql.jinja2",
                )

                assert filecmp.cmp(
                    expected_table_ddl_file_path,
                    create_audit_logs_workflow.pipeline_generator.table_file_path,
                )

                # Make sure that the output public view ddl file is as it is expected
                expected_table_ddl_file_path = Path(
                    Path(__file__).parent,
                    "expectations",
                    "test_create_audit_logs_pipeline_run",
                    "test26",
                    "device",
                    "create_public_test26_device_view.sql.jinja2",
                )

                assert filecmp.cmp(
                    expected_table_ddl_file_path,
                    create_audit_logs_workflow.pipeline_generator.view_file_path,
                )

                # Make sure that the docs.yaml file was created
                assert create_audit_logs_workflow.pipeline_generator.docs_file.exists()

                # Make sure that the output docs.yaml file is as expected
                expected_docs_file_path = Path(
                    Path(__file__).parent,
                    "expectations",
                    "test_create_audit_logs_pipeline_run",
                    "test26",
                    "device",
                    "docs.yaml",
                )

                with open(expected_docs_file_path, "r", encoding="utf-8") as f:
                    expected_docs = yaml.safe_load(f)

                with open(create_audit_logs_workflow.pipeline_generator.docs_file, "r", encoding="utf-8") as f:
                    output_docs = yaml.safe_load(f)

                assert expected_docs == output_docs

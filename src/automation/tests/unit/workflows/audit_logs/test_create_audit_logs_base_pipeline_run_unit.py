# Python Standard Library
import tempfile
from pathlib import Path
from unittest.mock import patch

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator
from automation.generators.audit_logs.exceptions import DataSourceNotAuditLogsCompliant
from automation.workflows.audit_logs import CreateBasePipelineWorkflow


@pytest.mark.parametrize(
    "database, schema_name, table_name, pipeline_filename",
    [
        (
            "testdb",
            "auditing",
            "audit_log_dml",
            "testdb-audit-log-dml.yaml",
        ),
    ],
)
@patch("automation.generators.audit_logs.AuditLogsPipelineGenerator.source_exists", return_value=True)
def test_create_audit_logs_base_pipeline_run_success(
    patched_source_exists,
    audit_logs_workflows_unit_tests_path,
    mock_github_repo,
    database,
    schema_name,
    table_name,
    pipeline_filename,
):
    with tempfile.TemporaryDirectory(dir=audit_logs_workflows_unit_tests_path) as test_dir:
        mock_github_repo.repo_path = Path(test_dir)

        # Mock the AuditLogsPipelineGenerator
        mock_pipeline_generator = AuditLogsPipelineGenerator(
            redshift=None,
            data_source=AuditLogsDataSource(database_name=database, schema_name=schema_name, table_name=table_name),
            pipeline_owner_email="test@test.test",
            region="test_region",
            root_path=mock_github_repo.repo_path,
        )

        # And use the mocked AuditLogsPipelineGenerator in the workflow
        create_base_pipeline_workflow = CreateBasePipelineWorkflow(
            pipeline_generator=mock_pipeline_generator,
            baku_repo=mock_github_repo,
            requester_email="test@test.test",
            related_jira_ticket="ABC-123",
        )

        create_base_pipeline_workflow.run()

        expectations_path = Path(
            audit_logs_workflows_unit_tests_path,
            "expectations",
            "test_create_audit_logs_base_pipeline_run",
            "pipelines",
            "n26-audit-logs",
            "testdb",
            "audit-log-dml",
        )

        with open(
            Path(test_dir, create_base_pipeline_workflow.pipeline_generator.pipeline_yaml_file_path),
            "r",
            encoding="utf-8",
        ) as f:
            output_pipeline = yaml.safe_load(f)

        with open(Path(expectations_path, pipeline_filename), "r", encoding="utf-8") as f:
            expected_pipeline = yaml.safe_load(f)

        # Assert that the pipeline yaml file is as expected
        assert output_pipeline == expected_pipeline

        # Assert that the pipeline folder exists
        assert create_base_pipeline_workflow.pipeline_generator.pipeline_exists()


@pytest.mark.parametrize(
    "database, schema_name, table_name",
    [
        (
            "testdb",
            "auditing",
            "audit_log_dml",
        ),
    ],
)
@patch("automation.generators.audit_logs.AuditLogsPipelineGenerator.source_exists", return_value=False)
def test_create_audit_logs_base_pipeline_run_failure(
    patched_source_exists,
    audit_logs_workflows_unit_tests_path,
    mock_github_repo,
    database,
    schema_name,
    table_name,
):
    with tempfile.TemporaryDirectory(dir=audit_logs_workflows_unit_tests_path) as test_dir:
        mock_github_repo.repo_path = Path(test_dir)

        # Mock the AuditLogsPipelineGenerator
        mock_pipeline_generator = AuditLogsPipelineGenerator(
            redshift=None,
            data_source=AuditLogsDataSource(database_name=database, schema_name=schema_name, table_name=table_name),
            pipeline_owner_email="test@test.test",
            region="test_region",
            root_path=mock_github_repo.repo_path,
        )

        # And use the mocked AuditLogsPipelineGenerator in the workflow
        create_base_pipeline_workflow = CreateBasePipelineWorkflow(
            pipeline_generator=mock_pipeline_generator,
            baku_repo=mock_github_repo,
            requester_email="test@test.test",
            related_jira_ticket="ABC-123",
        )

        with pytest.raises(DataSourceNotAuditLogsCompliant):
            create_base_pipeline_workflow.run()

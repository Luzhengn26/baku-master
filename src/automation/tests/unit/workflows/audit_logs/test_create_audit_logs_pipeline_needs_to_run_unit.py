# Python Standard Library
from pathlib import Path

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator
from automation.workflows import CreatePipelineWorkflow


@pytest.mark.parametrize(
    "database, schema_name, table_name, related_jira_ticket, requester_email, expected_exists",
    [
        ("testdb", "public", "test_table", "ABC-123", "requester@requester.requester", False),
        ("testdb", "public", "missing_table", "ABC-123", "requester@requester.requester", True),
    ],
)
def test_create_audit_logs_pipeline_needs_to_run(
    mock_github_repo,
    audit_logs_workflows_unit_tests_path,
    database,
    schema_name,
    table_name,
    related_jira_ticket,
    requester_email,
    expected_exists,
):

    mock_github_repo.repo_path = Path(
        audit_logs_workflows_unit_tests_path, "fixtures", "test_create_audit_logs_pipeline_needs_to_run"
    )

    audit_logs_pipeline_generator = AuditLogsPipelineGenerator(
        redshift=None,
        data_source=AuditLogsDataSource(database_name=database, schema_name=schema_name, table_name=table_name),
        root_path=mock_github_repo.repo_path,
    )

    create_audit_logs_workflow = CreatePipelineWorkflow(
        pipeline_generator=audit_logs_pipeline_generator,
        baku_repo=mock_github_repo,
        related_jira_ticket=related_jira_ticket,
        requester_email=requester_email,
    )

    assert create_audit_logs_workflow.needs_to_run() == expected_exists

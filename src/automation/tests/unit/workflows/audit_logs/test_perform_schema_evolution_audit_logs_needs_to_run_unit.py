# Python Standard Library
from pathlib import Path
from unittest.mock import patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator
from automation.workflows import PerformSchemaEvolutionWorkflow


@pytest.mark.parametrize(
    "database, schema_name, table_name, related_jira_ticket, requester_email, expected_exists",
    [
        # Positive case
        ("testdb", "public", "test_table", "ABC-123", "requester@requester.requester", True),
        # Negative case, the pipeline does not exist
        ("testdb", "public", "missing_table", "ABC-123", "requester@requester.requester", False),
        # Negative case, the schema has remained the same
        ("testdb", "public", "table_with_same_schema", "ABC-123", "requester@requester.requester", False),
    ],
)
def test_perform_schema_evolution_audit_logs_needs_to_run_unit(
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
        audit_logs_workflows_unit_tests_path, "fixtures", "test_perform_schema_evolution_audit_logs_needs_to_run_unit"
    )

    # Need to pretend that these are the source columns, as they are needed to compute which are (if any) the new columns
    with patch(
        "automation.generators.audit_logs.AuditLogsDataSource.source_exists",
        return_value=True,
    ) as _:
        with patch(
            "automation.generators.audit_logs.AuditLogsDataSource.get_columns",
            return_value=[{"column_name": "column_a"}, {"column_name": "column_b"}, {"column_name": "column_c"}],
        ) as _:

            audit_logs_pipeline_generator = AuditLogsPipelineGenerator(
                redshift=None,
                data_source=AuditLogsDataSource(database_name=database, schema_name=schema_name, table_name=table_name),
                root_path=mock_github_repo.repo_path,
            )

            perform_schema_evolution_workflow = PerformSchemaEvolutionWorkflow(
                pipeline_generator=audit_logs_pipeline_generator,
                baku_repo=mock_github_repo,
                related_jira_ticket=related_jira_ticket,
                requester_email=requester_email,
            )

            assert perform_schema_evolution_workflow.needs_to_run() == expected_exists

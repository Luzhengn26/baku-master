# Python Standard Library
from pathlib import Path
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator
from automation.workflows import PerformSchemaEvolutionWorkflow


@pytest.mark.parametrize(
    "database, source_file, table_name, related_jira_ticket, requester_email, expected_exists",
    [
        # Positive case
        (
            "testdb",
            "0013_create_schema_evolved_without_dropped_column.sql",
            "test_table",
            "ABC-123",
            "requester@requester.requester",
            True,
        ),
        # Negative case, the pipeline does not exist
        (
            "testdb",
            "0013_create_schema_evolved_without_dropped_column.sql",
            "missing_table",
            "ABC-123",
            "requester@requester.requester",
            False,
        ),
        # Negative case, the schema has remained the same
        (
            "testdb",
            "0014_create_table_with_same_schema.sql",
            "table_with_same_schema",
            "ABC-123",
            "requester@requester.requester",
            False,
        ),
    ],
)
def test_perform_schema_evolution_audit_logs_needs_to_run_integration(
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: callable,
    random_schema: str,
    mock_github_repo,
    audit_logs_workflows_integration_tests_path,
    database,
    source_file,
    table_name,
    related_jira_ticket,
    requester_email,
    expected_exists,
):
    with setup_and_reset_db(fixtures_for_setup=[source_file]):
        # Connect to local db
        with patch(
            "automation.generators.audit_logs.AuditLogsDataSource._get_db_credentials",
            new_callable=PropertyMock,
            return_value=fixtures_db_credentials,
        ) as _:
            mock_github_repo.repo_path = Path(
                audit_logs_workflows_integration_tests_path,
                "fixtures",
                "test_perform_schema_evolution_audit_logs_needs_to_run_integration",
            )

            audit_logs_pipeline_generator = AuditLogsPipelineGenerator(
                redshift=None,
                data_source=AuditLogsDataSource(
                    database_name=database, schema_name=random_schema, table_name=table_name
                ),
                root_path=mock_github_repo.repo_path,
            )

            perform_schema_evolution_workflow = PerformSchemaEvolutionWorkflow(
                pipeline_generator=audit_logs_pipeline_generator,
                baku_repo=mock_github_repo,
                related_jira_ticket=related_jira_ticket,
                requester_email=requester_email,
            )

            assert perform_schema_evolution_workflow.needs_to_run() == expected_exists

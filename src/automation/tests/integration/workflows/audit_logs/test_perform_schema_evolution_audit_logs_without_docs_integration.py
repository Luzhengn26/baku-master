# Python Standard Library
import tempfile
from collections.abc import Callable
from pathlib import Path
from shutil import copytree
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest
import yaml
from freezegun import freeze_time

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator
from automation.handlers.redshift import Redshift
from automation.workflows import PerformSchemaEvolutionWorkflow


@pytest.mark.parametrize(
    "scenario, database, source_files, source_table, requester_email, pipeline_owner_email, related_jira_ticket",
    [
        (
            "just_new_columns",
            "test26",
            [
                Path("0001_create_device_table.sql"),
                Path("0016_create_device_just_new_columns_table.sql"),
            ],
            "device",
            "requester@requester.requester",
            "owner@owner.owner",
            "ABC-123",
        ),
    ],
)
@freeze_time("2024-12-31 23:59:59")  # 20241231235959
def test_perform_schema_evolution_audit_logs_without_docs_integration(
    audit_logs_workflows_integration_tests_path,
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: Callable,
    random_schema: str,
    mock_github_repo,
    scenario: str,
    database: str,
    source_files: list[Path],
    source_table: str,
    requester_email: str,
    pipeline_owner_email: str,
    related_jira_ticket: str,
):
    """
    Test schema evolution when docs.yaml file doesn't exist.
    This test verifies that render_docs() is called to create the file.
    """
    with tempfile.TemporaryDirectory(dir=audit_logs_workflows_integration_tests_path) as repo_dir:

        fixture_folder = Path(
            audit_logs_workflows_integration_tests_path,
            "fixtures",
            "test_perform_schema_evolution_audit_logs_without_docs_integration",
            scenario,
        )

        copytree(
            str(fixture_folder),
            str(repo_dir),
            dirs_exist_ok=True,
        )

        # Connect to local db
        with setup_and_reset_db(fixtures_for_setup=source_files):
            with patch(
                "automation.generators.audit_logs.AuditLogsDataSource._get_db_credentials",
                new_callable=PropertyMock,
                return_value=fixtures_db_credentials,
            ) as _:
                with patch(
                    "automation.handlers.redshift.Redshift._get_db_credentials",
                    new_callable=PropertyMock,
                    return_value=fixtures_db_credentials,
                ) as _:
                    with patch(
                        "automation.generators.audit_logs.AuditLogsPipelineGenerator.get_current_redshift_schema_and_table",
                        return_value=(random_schema, f"{source_table}_{scenario}"),
                    ) as _:

                        mock_github_repo.repo_path = repo_dir

                        # Define the AuditLogsPipelineGenerator
                        pipeline_generator = AuditLogsPipelineGenerator(
                            redshift=Redshift(),
                            data_source=AuditLogsDataSource(
                                database_name=database,
                                schema_name=random_schema,
                                table_name=source_table,
                            ),
                            pipeline_owner_email=pipeline_owner_email,
                            root_path=mock_github_repo.repo_path,
                        )

                        # Verify docs file doesn't exist before workflow
                        assert not pipeline_generator.docs_file.exists()

                        # Define the PerformSchemaEvolutionWorkflow with the relevant mocked attributes
                        perform_schema_evolution_workflow = PerformSchemaEvolutionWorkflow(
                            pipeline_generator=pipeline_generator,
                            baku_repo=mock_github_repo,
                            requester_email=requester_email,
                            related_jira_ticket=related_jira_ticket,
                        )

                        perform_schema_evolution_workflow.run()

                        # Verify docs file was created
                        assert pipeline_generator.docs_file.exists()

                        # Make sure that the output docs.yaml file is as expected
                        expectation_folder_path = Path(
                            Path(__file__).parent,
                            "expectations",
                            "test_perform_schema_evolution_audit_logs_without_docs_integration",
                            scenario,
                            "pipelines",
                            "n26-audit-logs",
                            "test26",
                            "device",
                        )

                        with open(Path(expectation_folder_path, "docs.yaml"), "r", encoding="utf-8") as f:
                            expected_docs = yaml.safe_load(f)

                        with open(
                            perform_schema_evolution_workflow.pipeline_generator.docs_file,
                            "r",
                            encoding="utf-8",
                        ) as f:
                            output_docs = yaml.safe_load(f)

                        assert expected_docs == output_docs

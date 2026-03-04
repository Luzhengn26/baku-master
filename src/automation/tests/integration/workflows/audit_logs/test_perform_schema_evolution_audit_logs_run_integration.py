# Python Standard Library
import filecmp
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
        (
            "with_dropped_columns",
            "test26",
            [
                Path("0001_create_device_table.sql"),
                Path("0017_create_device_with_dropped_columns_table.sql"),
            ],
            "device",
            "requester@requester.requester",
            "owner@owner.owner",
            "ABC-123",
        ),
        (
            "with_super",
            "test26",
            [
                Path("0001_create_device_table.sql"),
                Path("0021_create_device_with_super_table.sql"),
            ],
            "device",
            "requester@requester.requester",
            "owner@owner.owner",
            "ABC-123",
        ),
    ],
)
@freeze_time("2024-12-31 23:59:59")  # 20241231235959
def test_perform_schema_evolution_audit_logs_run_integration(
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
    with tempfile.TemporaryDirectory(dir=audit_logs_workflows_integration_tests_path) as repo_dir:

        fixture_folder = Path(
            audit_logs_workflows_integration_tests_path,
            "fixtures",
            "test_perform_schema_evolution_audit_logs_run_integration",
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

                        # Define the PerformSchemaEvolutionWorkflow with the relevant mocked attributes
                        perform_schema_evolution_workflow = PerformSchemaEvolutionWorkflow(
                            pipeline_generator=pipeline_generator,
                            baku_repo=mock_github_repo,
                            requester_email=requester_email,
                            related_jira_ticket=related_jira_ticket,
                        )

                        perform_schema_evolution_workflow.run()

                        # Make sure that the output pipeline yaml file is as it is expected
                        expectation_folder_path = Path(
                            Path(__file__).parent,
                            "expectations",
                            "test_perform_schema_evolution_audit_logs_run_integration",
                            scenario,
                            "pipelines",
                            "n26-audit-logs",
                            "test26",
                            "device",
                        )

                        with open(Path(expectation_folder_path, "test26-device.yaml"), "r", encoding="utf-8") as f:
                            expected_pipeline = yaml.safe_load(f)

                        with open(
                            perform_schema_evolution_workflow.pipeline_generator.pipeline_yaml_file_path,
                            "r",
                            encoding="utf-8",
                        ) as f:
                            output_pipeline = yaml.safe_load(f)

                        assert expected_pipeline == output_pipeline

                        with open(
                            perform_schema_evolution_workflow.pipeline_generator.table_file_path, "r", encoding="utf-8"
                        ) as f:
                            output_table_ddl = f.read()

                        # Make sure that the output table ddl file is as it is expected
                        assert filecmp.cmp(
                            Path(expectation_folder_path, "create_test26_device_20241231235959_table.sql.jinja2"),
                            perform_schema_evolution_workflow.pipeline_generator.table_file_path,
                        ), f"Table DDL file is not as expected \n{output_table_ddl}"

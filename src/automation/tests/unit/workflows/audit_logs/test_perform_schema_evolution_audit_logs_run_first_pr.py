# Python Standard Library
import filecmp
import tempfile
from pathlib import Path
from shutil import copytree
from unittest.mock import Mock, patch

# Third Party Dependencies
import pytest
import yaml
from freezegun import freeze_time

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator
from automation.handlers.redshift import Redshift
from automation.workflows import PerformSchemaEvolutionWorkflow


@pytest.mark.parametrize(
    "database, schema_name, table_name, redshift_columns_data, source_columns, source_primary_keys, expected_files",
    [
        (
            "testdb",
            "public",
            "test_table",
            [
                {
                    "column_name": "test_column_a",
                    "column_type": "BIGINT",
                    "column_default": None,
                },
                {
                    "column_name": "test_column_b",
                    "column_type": "VARCHAR(64)",
                    "column_default": None,
                },
                {
                    "column_name": "test_column_c",
                    "column_type": "VARCHAR(256)",
                    "column_default": None,
                },
                {
                    "column_name": "dropped_column",
                    "column_type": "VARCHAR(128)",
                    "column_default": None,
                },
            ],
            [
                {
                    "column_name": "test_column_a",
                    "column_type": "BIGINT",
                    "column_indent": 11,
                    "column_default": None,
                },
                {
                    "column_name": "test_column_b",
                    "column_type": "VARCHAR(64)",
                    "column_indent": 11,
                    "column_default": None,
                },
                {
                    "column_name": "test_column_c",
                    "column_type": "VARCHAR(256)",
                    "column_indent": 11,
                    "column_default": None,
                },
                {
                    "column_name": "test_column_d",
                    "column_type": "VARCHAR(128)",
                    "column_indent": 11,
                    "column_default": None,
                },
                {
                    "column_name": "test_column_e",
                    "column_type": "TIMESTAMPTZ",
                    "column_indent": 11,
                    "column_default": None,
                },
                {
                    "column_name": "test_column_f",
                    "column_type": "VARCHAR",
                    "column_indent": 11,
                    "column_default": None,
                },
            ],
            ["test_column_a", "test_column_b"],
            {
                "pipeline_filename": "testdb-test-table.yaml",
                "table_filename": "create_testdb_test_table_20241231235959_table.sql.jinja2",
            },
        ),
    ],
)
@freeze_time("2024-12-31 23:59:59")  # 20241231235959
@patch.multiple(  # Patch methods related to second PR
    "automation.generators.audit_logs.AuditLogsPipelineGenerator",
    add_new_columns_to_view=Mock(return_value=None),
    pipeline_specific_adjustments=Mock(return_value=None),
    remove_old_set_of_jobs=Mock(return_value=None),
    remove_outdated_jinja_templates=Mock(return_value=None),
    reset_original_pipeline_schedule=Mock(return_value=None),
)
def test_perform_schema_evolution_audit_logs_run_first_pr(
    audit_logs_workflows_unit_tests_path,
    mock_github_repo,
    database,
    schema_name,
    table_name,
    redshift_columns_data,
    source_columns,
    source_primary_keys,
    expected_files,
):
    fixture_folder = Path(
        audit_logs_workflows_unit_tests_path,
        "fixtures",
        "test_perform_schema_evolution_audit_logs_run_first_pr",
    )
    with tempfile.TemporaryDirectory(dir=Path(fixture_folder)) as test_dir:

        # Replicate folder structure from fixtures to the temporary path
        # copytree accepts strings as input, does not accept PosixPath
        copytree(
            str(fixture_folder),
            str(test_dir),
            dirs_exist_ok=True,
        )
        mock_github_repo.repo_path = Path(test_dir)

        # Mock the AuditLogsPipelineGenerator
        mock_pipeline_generator = AuditLogsPipelineGenerator(
            redshift=Redshift(),
            data_source=AuditLogsDataSource(database_name=database, schema_name=schema_name, table_name=table_name),
            pipeline_owner_email="test@test.test",
            region="test_region",
            root_path=mock_github_repo.repo_path,
        )

        # Patch methods that interact with the data source (as this is just a unit test)
        with patch("automation.generators.audit_logs.AuditLogsPipelineGenerator.source_exists", return_value=True) as _:
            with patch(
                "automation.generators.audit_logs.AuditLogsDataSource.get_columns", return_value=source_columns
            ) as _:
                with patch(
                    "automation.generators.audit_logs.AuditLogsDataSource.get_primary_key_columns",
                    return_value=source_primary_keys,
                ) as _:
                    with patch(
                        "automation.handlers.redshift.Redshift.get_columns_datatype",
                        return_value=redshift_columns_data,
                    ) as _:

                        # And use the mocked AuditLogsPipelineGenerator in the workflow
                        perform_schema_evolution_workflow = PerformSchemaEvolutionWorkflow(
                            pipeline_generator=mock_pipeline_generator,
                            baku_repo=mock_github_repo,
                            requester_email="test@test.test",
                            related_jira_ticket="ABC-123",
                        )

                        perform_schema_evolution_workflow.run()

                        expectations_path = Path(
                            audit_logs_workflows_unit_tests_path,
                            "expectations",
                            "test_perform_schema_evolution_audit_logs_run_first_pr",
                            "pipelines",
                            "n26-audit-logs",
                            "testdb",
                            "test-table",
                        )

                        with open(
                            Path(
                                test_dir,
                                perform_schema_evolution_workflow.pipeline_generator.pipeline_yaml_file_path,
                            ),
                            "r",
                            encoding="utf-8",
                        ) as f:
                            output_pipeline = yaml.safe_load(f)

                        with open(
                            Path(expectations_path, expected_files["pipeline_filename"]),
                            "r",
                            encoding="utf-8",
                        ) as f:
                            expected_pipeline = yaml.safe_load(f)

                        # Assert that the pipeline yaml file is updated and as expected
                        assert output_pipeline == expected_pipeline

                        # Assert that the table ddl file is updated and as expected
                        assert filecmp.cmp(
                            Path(
                                test_dir,
                                perform_schema_evolution_workflow.pipeline_generator.table_file_path,
                            ),
                            Path(expectations_path, expected_files["table_filename"]),
                        ), "Comparison of the table failed"

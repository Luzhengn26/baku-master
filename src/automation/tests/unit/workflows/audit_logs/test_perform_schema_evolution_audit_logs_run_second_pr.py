# Python Standard Library
import filecmp
import tempfile
from pathlib import Path
from shutil import copytree
from unittest.mock import Mock, PropertyMock, patch

# Third Party Dependencies
import pytest
import yaml
from freezegun import freeze_time

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator
from automation.workflows import PerformSchemaEvolutionWorkflow


@pytest.mark.parametrize(
    "database, schema_name, table_name, source_columns, source_primary_keys, expected_files",
    [
        (
            "testdb",
            "public",
            "test_table",
            [
                {"column_name": "test_column_a", "column_type": "BIGINT", "column_indent": 11},
                {"column_name": "test_column_b", "column_type": "VARCHAR(64)", "column_indent": 11},
                {"column_name": "test_column_c", "column_type": "VARCHAR(256)", "column_indent": 11},
                {"column_name": "test_column_d", "column_type": "VARCHAR(128)", "column_indent": 11},
                {"column_name": "test_column_e", "column_type": "TIMESTAMPTZ", "column_indent": 11},
                {"column_name": "test_column_f", "column_type": "VARCHAR", "column_indent": 11},
            ],
            ["test_column_a", "test_column_b"],
            {
                "pipeline_filename": "testdb-test-table.yaml",
                "table_filename": "create_testdb_test_table_20241231235959_table.sql.jinja2",
                "public_view": "create_public_testdb_test_table_view.sql.jinja2",
            },
        ),
    ],
)
@freeze_time("2024-12-31 23:59:59")  # 20241231235959
@patch.multiple(
    "automation.generators.audit_logs.AuditLogsPipelineGenerator",
    extract_and_overwrite_original_schedule=Mock(return_value=None),
    add_new_set_of_versioned_jobs=Mock(return_value=None),
    render_table=Mock(return_value=None),
    source_exists=Mock(return_value=True),
    new_columns=PropertyMock(return_value=["test_column_d", "test_column_e", "test_column_f"]),
    complete_set_of_target_columns=PropertyMock(
        return_value=[
            {"column_name": "test_column_a", "column_type": "BIGINT", "column_indent": 11},
            {"column_name": "test_column_b", "column_type": "VARCHAR(64)", "column_indent": 11},
            {"column_name": "test_column_c", "column_type": "VARCHAR(256)", "column_indent": 11},
            {"column_name": "test_column_d", "column_type": "VARCHAR(128)", "column_indent": 11},
            {"column_name": "test_column_e", "column_type": "TIMESTAMPTZ", "column_indent": 11},
            {"column_name": "test_column_f", "column_type": "VARCHAR", "column_indent": 11},
        ]
    ),
)
def test_perform_schema_evolution_audit_logs_run_second_pr(
    audit_logs_workflows_unit_tests_path,
    mock_github_repo,
    database,
    schema_name,
    table_name,
    source_columns,
    source_primary_keys,
    expected_files,
):
    fixture_folder = Path(
        audit_logs_workflows_unit_tests_path,
        "fixtures",
        "test_perform_schema_evolution_audit_logs_run_second_pr",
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
            redshift=None,
            data_source=AuditLogsDataSource(database_name=database, schema_name=schema_name, table_name=table_name),
            pipeline_owner_email="test@test.test",
            region="test_region",
            root_path=mock_github_repo.repo_path,
        )

        mock_pipeline_generator.version = mock_pipeline_generator.generate_new_pipeline_version_suffix()
        mock_pipeline_generator._original_schedule = "22-59/30 * * * *"

        # Patch methods that interact with the data source (as this is just a unit test)
        with patch(
            "automation.generators.audit_logs.AuditLogsDataSource.get_columns", return_value=source_columns
        ) as _:
            with patch(
                "automation.generators.audit_logs.AuditLogsDataSource.get_primary_key_columns",
                return_value=source_primary_keys,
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
                    "test_perform_schema_evolution_audit_logs_run_second_pr",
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

                with open(Path(expectations_path, expected_files["pipeline_filename"]), "r", encoding="utf-8") as f:
                    expected_pipeline = yaml.safe_load(f)

                # Assert that the pipeline yaml file is updated and as expected
                assert output_pipeline == expected_pipeline

                # Assert that the view ddl file is updated and as expected
                assert filecmp.cmp(
                    Path(test_dir, perform_schema_evolution_workflow.pipeline_generator.view_file_path),
                    Path(expectations_path, expected_files["public_view"]),
                ), "Comparison of the public view failed"

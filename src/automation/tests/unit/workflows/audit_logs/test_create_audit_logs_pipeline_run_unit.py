# Python Standard Library
import filecmp
import tempfile
from pathlib import Path
from unittest.mock import patch

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator
from automation.workflows import CreatePipelineWorkflow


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
                "table_filename": "create_testdb_test_table_table.sql.jinja2",
                "public_view": "create_public_testdb_test_table_view.sql.jinja2",
            },
        ),
    ],
)
@patch("automation.generators.audit_logs.AuditLogsPipelineGenerator.source_exists", return_value=True)
def test_create_audit_logs_pipeline_run(
    patched_source_exists,
    audit_logs_workflows_unit_tests_path,
    mock_github_repo,
    database,
    schema_name,
    table_name,
    source_columns,
    source_primary_keys,
    expected_files,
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
        with patch(
            "automation.generators.audit_logs.AuditLogsDataSource.get_columns", return_value=source_columns
        ) as _:

            with patch(
                "automation.generators.audit_logs.AuditLogsDataSource.get_primary_key_columns",
                return_value=source_primary_keys,
            ) as _:

                # And use the mocked AuditLogsPipelineGenerator in the workflow
                create_audit_logs_workflow = CreatePipelineWorkflow(
                    pipeline_generator=mock_pipeline_generator,
                    baku_repo=mock_github_repo,
                    requester_email="test@test.test",
                    related_jira_ticket="ABC-123",
                )

                create_audit_logs_workflow.run()

                expectations_path = Path(
                    audit_logs_workflows_unit_tests_path,
                    "expectations",
                    "test_create_audit_logs_pipeline_run",
                    "pipelines",
                    "n26-audit-logs",
                    "testdb",
                    "test-table",
                )

                with open(
                    Path(test_dir, create_audit_logs_workflow.pipeline_generator.pipeline_yaml_file_path),
                    "r",
                    encoding="utf-8",
                ) as f:
                    output_pipeline = yaml.safe_load(f)

                with open(Path(expectations_path, expected_files["pipeline_filename"]), "r", encoding="utf-8") as f:
                    expected_pipeline = yaml.safe_load(f)

                # Assert that the pipeline folder exists
                assert create_audit_logs_workflow.pipeline_generator.pipeline_exists()

                # Assert that the pipeline yaml file is as expected
                assert output_pipeline == expected_pipeline

                # Assert that the table ddl file is as expected
                assert filecmp.cmp(
                    Path(test_dir, create_audit_logs_workflow.pipeline_generator.table_file_path),
                    Path(expectations_path, expected_files["table_filename"]),
                ), "Comparison of the table failed"

                # Assert that the view ddl file is as expected
                assert filecmp.cmp(
                    Path(test_dir, create_audit_logs_workflow.pipeline_generator.view_file_path),
                    Path(expectations_path, expected_files["public_view"]),
                ), "Comparison of the public view failed"

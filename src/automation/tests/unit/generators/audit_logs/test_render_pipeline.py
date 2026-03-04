# Python Standard Library
import tempfile
from pathlib import Path
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator


@patch("automation.generators.audit_logs.AuditLogsDataSource.source_exists", return_value=True)
@pytest.mark.parametrize(
    "source_columns, source_primary_keys, expected_pipeline_filename",
    [
        (
            [
                {
                    "column_name": "test_column_a",
                    "column_type": "VARCHAR(64)",
                },
                {
                    "column_name": "test_column_b",
                    "column_type": "VARCHAR(64)",
                },
                {
                    "column_name": "test_column_c",
                    "column_type": "VARCHAR(64)",
                },
            ],
            ["test_column_a", "test_column_b"],
            "vanilla_pipeline.yaml",
        ),
        (
            [
                {
                    "column_name": "test_column_a",
                    "column_type": "VARCHAR(64)",
                },
                {
                    "column_name": "test_column_b",
                    "column_type": "VARCHAR(64)",
                },
                {
                    "column_name": "test_column_c",
                    "column_type": "SUPER",
                },
            ],
            ["test_column_a", "test_column_b"],
            "super_pipeline.yaml",
        ),
        (
            [
                {
                    "column_name": "test_column_a",
                    "column_type": "VARCHAR(64)",
                },
                {
                    "column_name": "test_column_b",
                    "column_type": "VARCHAR(64)",
                },
                {
                    "column_name": "test_column_c",
                    "column_type": "VARCHAR(64)",
                },
            ],
            [],
            "pipeline_no_pks.yaml",
        ),
    ],
)
@patch("automation.generators.audit_logs.AuditLogsPipelineGenerator.pipeline_yaml_file_path", new_callable=PropertyMock)
def test_render_pipeline(
    mocked_pipeline_yaml_file_path,
    patched_source_exists,
    audit_logs_unit_tests_path,
    source_columns,
    source_primary_keys,
    expected_pipeline_filename,
):
    with tempfile.TemporaryDirectory(dir=audit_logs_unit_tests_path) as repo_dir:
        mocked_pipeline_yaml_file_path.return_value = Path(repo_dir, "test_pipeline.yaml")

        with patch(
            "automation.generators.audit_logs.AuditLogsDataSource.get_primary_key_columns",
            return_value=source_primary_keys,
        ) as _:

            with patch(
                "automation.generators.audit_logs.AuditLogsDataSource.get_columns",
                return_value=source_columns,
            ) as _:

                audit_logs_generator = AuditLogsPipelineGenerator(
                    redshift=None,
                    data_source=AuditLogsDataSource(
                        database_name="testdb", schema_name="public", table_name="test_table"
                    ),
                    pipeline_owner_email="test@test.test",
                    region="test_region",
                )

                audit_logs_generator.render_pipeline()

                expected_pipeline_yaml_file_path = Path(
                    Path(__file__).parent,
                    "expectations",
                    "test_render_pipeline",
                    expected_pipeline_filename,
                )

                with open(expected_pipeline_yaml_file_path, "r", encoding="utf-8") as f:
                    expected_pipeline = yaml.safe_load(f)

                with open(audit_logs_generator.pipeline_yaml_file_path, "r", encoding="utf-8") as f:
                    output_pipeline = yaml.safe_load(f)

            assert expected_pipeline == output_pipeline


@patch("automation.generators.audit_logs.AuditLogsPipelineGenerator.pipeline_yaml_file_path", new_callable=PropertyMock)
def test_render_pipeline_base_pipeline(
    mocked_pipeline_yaml_file_path,
    audit_logs_unit_tests_path,
):
    with tempfile.TemporaryDirectory(dir=audit_logs_unit_tests_path) as repo_dir:
        audit_logs_generator = AuditLogsPipelineGenerator(
            redshift=None,
            data_source=AuditLogsDataSource(database_name="testdb", schema_name="auditing", table_name="audit_log_dml"),
            pipeline_owner_email="test@test.test",
            region="test_region",
        )

        mocked_pipeline_yaml_file_path.return_value = Path(repo_dir, "test_pipeline.yaml")

        audit_logs_generator.render_pipeline()

        expected_pipeline_yaml_file_path = Path(
            Path(__file__).parent,
            "expectations",
            "test_render_pipeline",
            "base_pipeline.yaml",
        )

        with open(expected_pipeline_yaml_file_path, "r", encoding="utf-8") as f:
            expected_pipeline = yaml.safe_load(f)

        with open(audit_logs_generator.pipeline_yaml_file_path, "r", encoding="utf-8") as f:
            output_pipeline = yaml.safe_load(f)

    assert expected_pipeline == output_pipeline

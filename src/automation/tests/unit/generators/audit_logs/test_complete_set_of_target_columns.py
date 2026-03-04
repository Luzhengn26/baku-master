# Python Standard Library
from pathlib import Path
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator
from automation.handlers.redshift import Redshift


@pytest.mark.parametrize(
    "pipeline_filename, redshift_columns_data, source_column_data, expected_complete_set_of_target_columns",
    [
        (
            "pipeline.yaml",
            [
                {
                    "column_name": "test_column_a",
                    "column_type": "BIGINT",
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
            ],
            [
                {
                    "column_name": "test_column_a",
                    "column_type": "BIGINT",
                    "column_default": None,
                    "column_indent": 6,
                },
                {
                    "column_name": "dropped_column",
                    "column_type": "VARCHAR(128)",
                    "column_default": None,
                    "column_indent": 5,
                },
                {
                    "column_name": "test_column_b",
                    "column_type": "VARCHAR(64)",
                    "column_default": None,
                    "column_indent": 6,
                },
                {
                    "column_name": "test_column_c",
                    "column_type": "VARCHAR(256)",
                    "column_default": None,
                    "column_indent": 6,
                },
            ],
        ),
        (
            "pipeline_does_not_exist.yaml",
            [],
            [
                {
                    "column_name": "test_column_a",
                    "column_type": "BIGINT",
                    "column_default": None,
                    "column_indent": 6,
                },
                {
                    "column_name": "test_column_b",
                    "column_type": "VARCHAR(64)",
                    "column_default": None,
                    "column_indent": 6,
                },
                {
                    "column_name": "test_column_c",
                    "column_type": "VARCHAR(256)",
                    "column_default": None,
                    "column_indent": 6,
                },
            ],
            [
                {
                    "column_name": "test_column_a",
                    "column_type": "BIGINT",
                    "column_default": None,
                    "column_indent": 6,
                },
                {
                    "column_name": "test_column_b",
                    "column_type": "VARCHAR(64)",
                    "column_default": None,
                    "column_indent": 6,
                },
                {
                    "column_name": "test_column_c",
                    "column_type": "VARCHAR(256)",
                    "column_default": None,
                    "column_indent": 6,
                },
            ],
        ),
    ],
)
def test_complete_set_of_target_columns(
    audit_logs_unit_tests_path,
    pipeline_filename,
    redshift_columns_data: list[dict],
    source_column_data: list[dict],
    expected_complete_set_of_target_columns: dict,
):

    fixture_pipeline_yaml_file_path = Path(
        audit_logs_unit_tests_path,
        "fixtures",
        "test_complete_set_of_target_columns",
        pipeline_filename,
    )

    with patch(
        "automation.generators.audit_logs.AuditLogsPipelineGenerator.pipeline_yaml_file_path",
        new_callable=PropertyMock,
        return_value=fixture_pipeline_yaml_file_path,
    ) as _:

        with patch(
            "automation.generators.audit_logs.AuditLogsDataSource.get_columns",
            return_value=source_column_data,
        ) as _:
            with patch(
                "automation.handlers.redshift.Redshift.get_columns_datatype",
                return_value=redshift_columns_data,
            ) as _:

                audit_log_pipeline_generator = AuditLogsPipelineGenerator(
                    redshift=Redshift(),
                    data_source=AuditLogsDataSource(
                        database_name="test_db", schema_name="test_schema", table_name="test_table"
                    ),
                )

                assert (
                    audit_log_pipeline_generator.complete_set_of_target_columns
                    == expected_complete_set_of_target_columns
                )

# Python Standard Library
import filecmp
import tempfile
from pathlib import Path
from unittest.mock import patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator


@pytest.mark.parametrize(
    "test_case, view_schema, database_name, schema_name, table_name, source_columns, current_state_view_schema",
    [
        (
            "public_view",
            "public",
            "testdb",
            "public",
            "test_table",
            [{"column_name": "test_column_a"}, {"column_name": "test_column_b"}, {"column_name": "test_column_c"}],
            "etl_reporting",
        ),
        (
            "private_view",
            "private",
            "testdb",
            "public",
            "test_table",
            [{"column_name": "test_column_a"}, {"column_name": "test_column_b"}, {"column_name": "test_column_c"}],
            "private",
        ),
    ],
)
@patch("automation.generators.audit_logs.AuditLogsDataSource.source_exists", return_value=True)
def test_render_view(
    patched_source_exists,
    audit_logs_unit_tests_path,
    test_case,
    view_schema,
    database_name,
    schema_name,
    table_name,
    source_columns,
    current_state_view_schema,
):
    with tempfile.TemporaryDirectory(dir=audit_logs_unit_tests_path) as folder_with_output_views:
        audit_logs_pipeline_generator = AuditLogsPipelineGenerator(
            redshift=None,
            data_source=AuditLogsDataSource(
                database_name=database_name, table_name=table_name, schema_name=schema_name
            ),
            view_schema=view_schema,
            current_state_view_schema=current_state_view_schema,
        )
        with patch(
            "automation.generators.audit_logs.AuditLogsDataSource.get_columns", return_value=source_columns
        ) as _:

            output_file_path = Path(
                folder_with_output_views, f"create_{view_schema}_{database_name}_{table_name}_view.sql.jinja2"
            )

            audit_logs_pipeline_generator.render_views(output_file_path)

            folder_with_expected_views = Path(
                Path(__file__).parent,
                "expectations",
                "test_render_views",
                test_case,
            )

            assert filecmp.cmp(
                Path(folder_with_expected_views, audit_logs_pipeline_generator.view_file_path.name), output_file_path
            ), f"Comparison of {output_file_path.name} failed"

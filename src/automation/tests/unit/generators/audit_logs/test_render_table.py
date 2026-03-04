# Python Standard Library
import filecmp
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator


@patch.multiple(
    "automation.generators.audit_logs.AuditLogsDataSource",
    source_exists=Mock(return_value=True),
    get_columns=Mock(
        return_value=[
            {
                "column_name": "test_column_a",
                "column_type": "BIGINT",
                "column_indent": 11,
                "column_default": 123456,
            },
            {
                "column_name": "test_column_b",
                "column_type": "VARCHAR(64)",
                "column_indent": 11,
                "column_default": "'abc'",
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
                "column_default": "'xyz'",
            },
        ]
    ),
)
def test_render_table(
    audit_logs_unit_tests_path,
):
    with tempfile.TemporaryDirectory(dir=audit_logs_unit_tests_path) as repo_dir:
        audit_logs_data_source = AuditLogsPipelineGenerator(
            redshift=None,
            data_source=AuditLogsDataSource(database_name="testdb", schema_name="public", table_name="test_table"),
        )

        output_file_path = Path(repo_dir, "table.sql.jinja2")

        audit_logs_data_source.render_table(output_file_path=output_file_path)

        expected_table_file_path = Path(
            Path(__file__).parent,
            "expectations",
            "test_render_table",
            "table.sql.jinja2",
        )

        assert filecmp.cmp(
            expected_table_file_path,
            output_file_path,
        )

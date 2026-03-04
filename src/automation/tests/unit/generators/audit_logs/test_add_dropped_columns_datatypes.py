# Python Standard Library
from pathlib import Path
from unittest.mock import Mock, PropertyMock, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsPipelineGenerator


@pytest.mark.parametrize(
    "ordered_columns, most_recent_table_ddl_path, dropped_columns, expected_add_dropped_columns_datatypes",
    [
        (
            [
                {
                    "column_name": "old_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
                {
                    "column_name": "dropped_column",
                    "column_type": None,
                    "column_default": None,
                    "column_indent": None,
                },
                {
                    "column_name": "new_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
            ],
            "table_ddl_with_dropped_varchar.sql.jinja2",
            ["dropped_column"],
            [
                {
                    "column_name": "old_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
                {
                    "column_name": "dropped_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": None,
                    "column_indent": None,
                },
                {
                    "column_name": "new_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
            ],
        ),
        (
            [
                {
                    "column_name": "old_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
                {
                    "column_name": "dropped_column",
                    "column_type": None,
                    "column_default": None,
                    "column_indent": None,
                },
                {
                    "column_name": "new_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
            ],
            "table_ddl_with_dropped_numeric.sql.jinja2",
            ["dropped_column"],
            [
                {
                    "column_name": "old_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
                {
                    "column_name": "dropped_column",
                    "column_type": "NUMERIC(1,2)",
                    "column_default": None,
                    "column_indent": None,
                },
                {
                    "column_name": "new_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
            ],
        ),
        (
            [
                {
                    "column_name": "old_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
                {
                    "column_name": "dropped_column",
                    "column_type": None,
                    "column_default": None,
                    "column_indent": None,
                },
                {
                    "column_name": "new_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
            ],
            "table_ddl_with_dropped_datetime_with_timezone.sql.jinja2",
            ["dropped_column"],
            [
                {
                    "column_name": "old_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
                {
                    "column_name": "dropped_column",
                    "column_type": "TIMESTAMP WITH TIME ZONE",
                    "column_default": None,
                    "column_indent": None,
                },
                {
                    "column_name": "new_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
            ],
        ),
        (
            [
                {
                    "column_name": "old_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
                {
                    "column_name": "dropped_column",
                    "column_type": None,
                    "column_default": None,
                    "column_indent": None,
                },
                {
                    "column_name": "new_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
            ],
            "table_ddl_with_default.sql.jinja2",
            ["dropped_column"],
            [
                {
                    "column_name": "old_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
                {
                    "column_name": "dropped_column",
                    "column_type": "NUMERIC(1,2)",
                    "column_default": "123456789",
                    "column_indent": None,
                },
                {
                    "column_name": "new_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
            ],
        ),
        (
            [
                {
                    "column_name": "Email",
                    "column_type": "VARCHAR(64)",
                    "column_default": None,
                    "column_indent": 42,
                },
                {
                    "column_name": "EmailEncodingKey",
                    "column_type": "VARCHAR(64)",
                    "column_default": None,
                    "column_indent": 42,
                },
                {
                    "column_name": "EmailStatus",
                    "column_type": "VARCHAR(64)",
                    "column_default": None,
                    "column_indent": 42,
                },
            ],
            "table_ddl_with_no_dropped_columns.sql.jinja2",
            [],
            [
                {
                    "column_name": "Email",
                    "column_type": "VARCHAR(64)",
                    "column_default": None,
                    "column_indent": 42,
                },
                {
                    "column_name": "EmailEncodingKey",
                    "column_type": "VARCHAR(64)",
                    "column_default": None,
                    "column_indent": 42,
                },
                {
                    "column_name": "EmailStatus",
                    "column_type": "VARCHAR(64)",
                    "column_default": None,
                    "column_indent": 42,
                },
            ],
        ),
    ],
)
@patch.multiple(
    "automation.generators.audit_logs.AuditLogsPipelineGenerator",
    __abstractmethods__=set(),
    __init__=Mock(return_value=None),
)
def test_add_dropped_columns_datatypes(
    ordered_columns,
    most_recent_table_ddl_path,
    dropped_columns,
    expected_add_dropped_columns_datatypes,
):

    fixture_most_recent_table_ddl_path = Path(
        Path(__file__).parent, "fixtures", "test_add_dropped_columns_datatypes", most_recent_table_ddl_path
    )

    with patch(
        "automation.generators.audit_logs.AuditLogsPipelineGenerator.most_recent_table_ddl_path",
        new_callable=PropertyMock,
        return_value=fixture_most_recent_table_ddl_path,
    ) as _:

        with patch(
            "automation.generators.audit_logs.AuditLogsPipelineGenerator.dropped_columns",
            new_callable=PropertyMock,
            return_value=dropped_columns,
        ) as _:

            audit_log_pipeline_generator = AuditLogsPipelineGenerator()

            assert (
                audit_log_pipeline_generator.add_dropped_columns_datatypes(ordered_columns)
                == expected_add_dropped_columns_datatypes
            )

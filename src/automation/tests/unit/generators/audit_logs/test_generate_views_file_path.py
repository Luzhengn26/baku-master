# Python Standard Library
from pathlib import Path

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator


@pytest.mark.parametrize(
    "view_schema, database, table_name, expected_views_path",
    [
        (
            "public",
            "testdb",
            "test_table",
            Path("pipelines/n26-audit-logs/testdb/test-table/create_public_testdb_test_table_view.sql.jinja2"),
        ),
        (
            "private",
            "testdb",
            "test_table",
            Path("pipelines/n26-audit-logs/testdb/test-table/create_private_testdb_test_table_view.sql.jinja2"),
        ),
    ],
)
def test_generate_view_file_path(view_schema, database, table_name, expected_views_path):

    audit_logs_data_source = AuditLogsPipelineGenerator(
        redshift=None,
        data_source=AuditLogsDataSource(
            database_name=database,
            schema_name="public",
            table_name=table_name,
        ),
        view_schema=view_schema,
    )

    assert audit_logs_data_source.view_file_path == expected_views_path

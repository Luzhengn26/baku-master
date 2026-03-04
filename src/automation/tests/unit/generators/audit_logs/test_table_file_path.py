# Python Standard Library
from pathlib import Path

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator


@pytest.mark.parametrize(
    "database, schema_name, table_name, version, expected_table_file_path",
    [
        (
            "testdb",
            "public",
            "test_table",
            None,
            Path("pipelines/n26-audit-logs/testdb/test-table/create_testdb_test_table_table.sql.jinja2"),
        ),
        (
            "testdb",
            "public",
            "test_table",
            2040101000000,
            Path("pipelines/n26-audit-logs/testdb/test-table/create_testdb_test_table_2040101000000_table.sql.jinja2"),
        ),
    ],
)
def test_table_file_path(
    database,
    schema_name,
    table_name,
    version,
    expected_table_file_path,
):
    audit_logs_data_source = AuditLogsPipelineGenerator(
        redshift=None,
        data_source=AuditLogsDataSource(database_name=database, table_name=table_name, schema_name=schema_name),
    )
    audit_logs_data_source.version = version

    assert audit_logs_data_source.table_file_path == expected_table_file_path

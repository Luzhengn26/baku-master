# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource


@pytest.mark.parametrize(
    "database_name, schema_name, table_name, expected_source_object_name",
    [
        ("testdb", "public", "test_table", "testdb.public.test_table"),
    ],
)
def test_source_object_name(database_name, schema_name, table_name, expected_source_object_name):
    audit_logs_data_source = AuditLogsDataSource(
        database_name=database_name,
        table_name=table_name,
        schema_name=schema_name,
    )

    assert audit_logs_data_source.source_object_name == expected_source_object_name

# Python Standard Library
from unittest.mock import MagicMock, Mock

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource


@pytest.mark.parametrize(
    "database, table_name, schema_name, source_db_data, expected_source_exists",
    [
        ("test", "test_schema", "test_table", None, False),
        ("test", "test_schema", "test_table", True, True),
    ],
)
def test_source_exists_unit(database, table_name, schema_name, source_db_data, expected_source_exists):
    audit_log_data_source = AuditLogsDataSource(database_name=database, table_name=table_name, schema_name=schema_name)

    context = MagicMock(spec=["__enter__", "__exit__"])
    cursor = Mock(spec=["execute", "fetchone"])

    cursor.fetchone.return_value = source_db_data
    context.__enter__.return_value = (1, cursor)

    audit_log_data_source.db_connection = lambda: context
    source_exists = audit_log_data_source.source_exists()

    assert source_exists == expected_source_exists

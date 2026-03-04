# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource


@pytest.fixture
def data_source():
    """Fixture to create an AuditLogsDataSource instance."""
    return AuditLogsDataSource(database_name="test_db", schema_name="test_schema", table_name="test_table")

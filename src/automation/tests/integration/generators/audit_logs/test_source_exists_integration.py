# Python Standard Library
from collections.abc import Callable
from pathlib import Path
from unittest import mock
from unittest.mock import PropertyMock

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource


@pytest.mark.parametrize(
    "source_file,table_name,expected_result",
    [
        (Path("0001_create_device_table.sql"), "device", True),
        (Path("0001_create_device_table.sql"), "not_device", False),
    ],
)
def test_source_exists_integration(
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: Callable,
    random_schema: str,
    source_file: Path,
    table_name: str,
    expected_result: bool,
):
    with setup_and_reset_db(fixtures_for_setup=[source_file]):
        with mock.patch(
            "automation.generators.audit_logs.AuditLogsDataSource._get_db_credentials",
            new_callable=PropertyMock,
            return_value=fixtures_db_credentials,
        ) as _:
            data_source = AuditLogsDataSource(database_name="test26", schema_name=random_schema, table_name=table_name)
            exists = data_source.source_exists()
            assert exists == expected_result

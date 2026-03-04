# Python Standard Library
from collections.abc import Callable
from pathlib import Path
from unittest import mock
from unittest.mock import PropertyMock

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource
from automation.generators.exceptions import DataSourceException, DataSourceMissingTable


@pytest.mark.parametrize(
    "source_file,table_name,expected_result",
    [
        (Path("0007_create_single_primary_key.sql"), "single_primary_key", ["column_a"]),
        (Path("0008_create_multiple_primary_key.sql"), "multiple_primary_key", ["column_a", "column_b"]),
        (Path("0009_create_no_primary_key.sql"), "no_primary_key", []),
    ],
)
def test_get_primary_key_columns_integration_success(
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: Callable,
    random_schema: str,
    source_file: str,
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
            primary_keys = data_source.get_primary_key_columns()
            assert primary_keys == expected_result


@pytest.mark.parametrize(
    "source_file,table_name,expected_exception",
    [
        (
            Path("0005_create_file_upload_dropped_table.sql"),
            "this_is_not_the_name_of_the_table",
            DataSourceMissingTable,
        ),
    ],
)
def test_get_primary_key_columns_integration_failure(
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: Callable,
    random_schema: str,
    source_file: str,
    table_name: str,
    expected_exception: DataSourceException,
):
    with setup_and_reset_db(fixtures_for_setup=[source_file]):
        with mock.patch(
            "automation.generators.audit_logs.AuditLogsDataSource._get_db_credentials",
            new_callable=PropertyMock,
            return_value=fixtures_db_credentials,
        ) as _:
            data_source = AuditLogsDataSource(database_name="test26", schema_name=random_schema, table_name=table_name)
            with pytest.raises(expected_exception):
                _ = data_source.get_primary_key_columns()

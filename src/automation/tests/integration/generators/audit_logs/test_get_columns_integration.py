# Python Standard Library
from collections.abc import Callable
from pathlib import Path
from unittest import mock
from unittest.mock import PropertyMock

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource
from automation.generators.exceptions import DataSourceException, DataSourceMissingTable, DataSourceTableWithNoColumns

positive_test_cases = {
    # positive scenarios
    # here we check if the method `get_current_table_columns` provides an expected behavior when the
    # search input and the actual name of the table in the database are with the same cases
    "positive scenario: source table and search input are in lowercase": (
        Path("0001_create_device_table.sql"),
        "device",
        [
            {"column_indent": 20, "column_name": "id", "column_type": "BIGINT", "column_default": None},
            {"column_indent": 9, "column_name": "n26_device_id", "column_type": "VARCHAR(36)", "column_default": None},
            {"column_indent": 11, "column_name": "n26_user_id", "column_type": "VARCHAR(36)", "column_default": None},
            {"column_indent": 12, "column_name": "public_key", "column_type": "VARCHAR(256)", "column_default": None},
            {
                "column_indent": 0,
                "column_name": "private_key_passphrase",
                "column_type": "VARCHAR(256)",
                "column_default": "'ThisIsAPrivateKey'::TEXT",
            },
            {"column_indent": 16, "column_name": "status", "column_type": "VARCHAR(1024)", "column_default": None},
            {"column_indent": 15, "column_name": "created", "column_type": "TIMESTAMPTZ", "column_default": None},
            {"column_indent": 15, "column_name": "updated", "column_type": "TIMESTAMPTZ", "column_default": None},
            {"column_indent": 14, "column_name": "key_type", "column_type": "VARCHAR(1024)", "column_default": None},
            {
                "column_indent": 5,
                "column_name": "initial_paired_on",
                "column_type": "TIMESTAMPTZ",
                "column_default": None,
            },
            {"column_indent": 11, "column_name": "repaired_on", "column_type": "TIMESTAMPTZ", "column_default": None},
            {"column_indent": 14, "column_name": "verified", "column_type": "BOOLEAN", "column_default": None},
            {"column_indent": 19, "column_name": "key", "column_type": "VARCHAR", "column_default": None},
            {"column_indent": 17, "column_name": "value", "column_type": "INTEGER", "column_default": "5"},
            {"column_indent": 12, "column_name": "is_deleted", "column_type": "BOOLEAN", "column_default": "false"},
            {"column_indent": 18, "column_name": "tags", "column_type": "VARCHAR(MAX)", "column_default": None},
        ],
    ),
    "positive scenario: source table and search input are in uppercase": (
        Path("0003_create_device_table_uppercase.sql"),
        "DEVICE",
        [
            {"column_indent": 20, "column_name": "id", "column_type": "BIGINT", "column_default": None},
            {"column_indent": 9, "column_name": "n26_device_id", "column_type": "VARCHAR(36)", "column_default": None},
            {"column_indent": 11, "column_name": "n26_user_id", "column_type": "VARCHAR(36)", "column_default": None},
            {"column_indent": 12, "column_name": "public_key", "column_type": "VARCHAR(256)", "column_default": None},
            {
                "column_indent": 0,
                "column_name": "private_key_passphrase",
                "column_type": "VARCHAR(256)",
                "column_default": None,
            },
            {"column_indent": 16, "column_name": "status", "column_type": "VARCHAR(1024)", "column_default": None},
            {"column_indent": 15, "column_name": "created", "column_type": "TIMESTAMPTZ", "column_default": None},
            {"column_indent": 15, "column_name": "updated", "column_type": "TIMESTAMPTZ", "column_default": None},
            {"column_indent": 14, "column_name": "key_type", "column_type": "VARCHAR(1024)", "column_default": None},
            {
                "column_indent": 5,
                "column_name": "initial_paired_on",
                "column_type": "TIMESTAMPTZ",
                "column_default": None,
            },
            {"column_indent": 11, "column_name": "repaired_on", "column_type": "TIMESTAMPTZ", "column_default": None},
            {"column_indent": 14, "column_name": "verified", "column_type": "BOOLEAN", "column_default": None},
            {"column_indent": 19, "column_name": "key", "column_type": "VARCHAR", "column_default": None},
            {"column_indent": 14, "column_name": "metadata", "column_type": "SUPER", "column_default": None},
        ],
    ),
    "positive scenario: source table and search input are in CamelCase": (
        Path("0004_create_device_table_camel_case.sql"),
        "DeviceTable",
        [
            {"column_indent": 20, "column_name": "id", "column_type": "BIGINT", "column_default": None},
            {"column_indent": 9, "column_name": "n26_device_id", "column_type": "VARCHAR(36)", "column_default": None},
            {"column_indent": 11, "column_name": "n26_user_id", "column_type": "VARCHAR(36)", "column_default": None},
            {"column_indent": 12, "column_name": "public_key", "column_type": "VARCHAR(256)", "column_default": None},
            {
                "column_indent": 0,
                "column_name": "private_key_passphrase",
                "column_type": "VARCHAR(256)",
                "column_default": None,
            },
            {"column_indent": 16, "column_name": "status", "column_type": "VARCHAR(1024)", "column_default": None},
            {"column_indent": 15, "column_name": "created", "column_type": "TIMESTAMPTZ", "column_default": None},
            {"column_indent": 15, "column_name": "updated", "column_type": "TIMESTAMPTZ", "column_default": None},
            {"column_indent": 14, "column_name": "key_type", "column_type": "VARCHAR(1024)", "column_default": None},
            {
                "column_indent": 5,
                "column_name": "initial_paired_on",
                "column_type": "TIMESTAMPTZ",
                "column_default": None,
            },
            {"column_indent": 11, "column_name": "repaired_on", "column_type": "TIMESTAMPTZ", "column_default": None},
            {"column_indent": 14, "column_name": "verified", "column_type": "BOOLEAN", "column_default": None},
            {"column_indent": 19, "column_name": "key", "column_type": "VARCHAR", "column_default": None},
            {"column_indent": 14, "column_name": "metadata", "column_type": "SUPER", "column_default": None},
        ],
    ),
}


@pytest.mark.parametrize(
    "source_file,source_table,expected_result", positive_test_cases.values(), ids=positive_test_cases.keys()
)
def test_get_columns_positive_cases(
    fixtures_db_credentials,
    setup_and_reset_db: Callable,
    random_schema: str,
    source_file: Path,
    source_table: str,
    expected_result: list[dict[str, str]],
):
    with setup_and_reset_db(fixtures_for_setup=[source_file]):
        with mock.patch(
            "automation.generators.audit_logs.AuditLogsDataSource._get_db_credentials",
            new_callable=PropertyMock,
            return_value=fixtures_db_credentials,
        ) as _:
            data_source = AuditLogsDataSource(
                database_name="test26",
                schema_name=random_schema,
                table_name=source_table,
            )
            columns_found = data_source.get_columns()
            assert columns_found == expected_result


negative_test_cases = {
    # negative scenarios
    # here we check if the method `get_current_table_columns` provides an expected behavior when the
    # search input and the actual name of the table in the database are with different cases
    "negative scenario: source table name is in lower case and the search input is in uppercase": (
        Path("0001_create_device_table.sql"),
        "DEVICE",
        DataSourceMissingTable,
    ),
    "negative scenario: source table name is in upper case and the search input is in lower": (
        Path("0003_create_device_table_uppercase.sql"),
        "device",
        DataSourceMissingTable,
    ),
    "negative scenario: source table name is in camel case and the search input is in lower": (
        Path("0004_create_device_table_camel_case.sql"),
        "devicetable",
        DataSourceMissingTable,
    ),
    "negative scenario: table actually exists but does not have any columns": (
        Path("0006_create_table_with_no_columns.sql"),
        "table_with_no_columns",
        DataSourceTableWithNoColumns,
    ),
}


@pytest.mark.parametrize(
    "source_file,source_table,expected_exception", negative_test_cases.values(), ids=negative_test_cases.keys()
)
def test_get_columns_negative_cases(
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: Callable,
    random_schema: str,
    source_file: Path,
    source_table: str,
    expected_exception: DataSourceException,
):
    with setup_and_reset_db(fixtures_for_setup=[source_file]):
        with mock.patch(
            "automation.generators.audit_logs.AuditLogsDataSource._get_db_credentials",
            new_callable=PropertyMock,
            return_value=fixtures_db_credentials,
        ) as _:
            data_source = AuditLogsDataSource(
                database_name="test26",
                schema_name=random_schema,
                table_name=source_table,
            )
            with pytest.raises(expected_exception):
                _ = data_source.get_columns()

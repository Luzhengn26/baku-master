# Python Standard Library
from unittest.mock import patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.exceptions import DataSourceMissingPrimaryKeyException, DataSourceMissingTable
from automation.generators.salesforce.salesforce_data_source import SalesforceDataSource


@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource.source_exists", return_value=True)
@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource._probe_salesforce_columns")
def test_salesforce_get_primary_key_columns_success(mocked_probe_salesforce_column, mocked_source_exists):
    # Mock Salesforce probe_salesforce_column return value with id as primary key
    mocked_probe_salesforce_column.return_value = [
        {"name": "Id", "type": "id"},
        {"name": "Name", "type": "string"},
    ]
    salesforce_data_source = SalesforceDataSource(table_name="TestTable")

    primary_keys = salesforce_data_source.get_primary_key_columns()
    assert primary_keys == ["Id"]


@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource.source_exists", return_value=True)
@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource._probe_salesforce_columns")
def test_salesforce_get_primary_key_columns_no_primary_key(mocked_probe_salesforce_column, mocked_source_exists):
    # Mock Salesforce probe_salesforce_column return value with id as primary key
    mocked_probe_salesforce_column.return_value = [
        {"name": "Name", "type": "string"},
        {"name": "Email", "type": "string"},
    ]

    salesforce_data_source = SalesforceDataSource(table_name="TestTable")

    with pytest.raises(DataSourceMissingPrimaryKeyException) as exc_info:
        salesforce_data_source.get_primary_key_columns()

    assert str(exc_info.value) == "Couldn't determine primary key for TestTable"


@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource.source_exists", return_value=False)
def test_salesforce_get_primary_key_columns_table_does_not_exist(mocked_source_exists):
    # Mock source_exists to return False
    salesforce_data_source = SalesforceDataSource(table_name="TestTable")
    with pytest.raises(DataSourceMissingTable) as exc_info:
        salesforce_data_source.get_primary_key_columns()

    assert str(exc_info.value) == "The object TestTable does not exist"

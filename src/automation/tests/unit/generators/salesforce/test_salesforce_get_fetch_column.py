# Python Standard Library
from unittest.mock import patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.exceptions import DataSourceMissingFetchColumnException, DataSourceMissingTable
from automation.generators.salesforce.salesforce_data_source import SalesforceDataSource


@pytest.fixture
def salesforce_data_source():
    return SalesforceDataSource(table_name="TestTable")


@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource.source_exists")
@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource.get_columns")
@pytest.mark.parametrize(
    "columns, expected_fetch_column",
    [
        ([{"column_name": "SystemModstamp"}, {"column_name": "CreatedDate"}], "SystemModstamp"),
        ([{"column_name": "CreatedDate"}], "CreatedDate"),
    ],
)
def test_salesforce_get_fetch_column(
    mock_get_columns, mock_source_exists, salesforce_data_source, columns, expected_fetch_column
):
    mock_source_exists.return_value = True
    mock_get_columns.return_value = columns

    fetch_column = salesforce_data_source.get_fetch_column()
    assert fetch_column == expected_fetch_column


@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource.source_exists")
@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource.get_columns")
def test_salesforce_get_fetch_column_raises_missing_fetch_column(
    mock_get_columns, mock_source_exists, salesforce_data_source
):
    mock_source_exists.return_value = True
    mock_get_columns.return_value = [
        {"column_name": "OtherColumn"},
    ]

    with pytest.raises(DataSourceMissingFetchColumnException) as exc_info:
        salesforce_data_source.get_fetch_column()

    assert str(exc_info.value) == "Could not find a known fetch column for TestTable"


@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource.source_exists")
def test_salesforce_get_fetch_column_raises_missing_table(mock_source_exists, salesforce_data_source):
    mock_source_exists.return_value = False

    with pytest.raises(DataSourceMissingTable) as exc_info:
        salesforce_data_source.get_fetch_column()

    assert str(exc_info.value) == "The object TestTable does not exist"

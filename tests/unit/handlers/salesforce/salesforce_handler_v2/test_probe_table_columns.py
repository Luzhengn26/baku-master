# Python Standard Library
from collections import OrderedDict

# Third Party Dependencies
import pytest


@pytest.mark.parametrize(
    "describe_return_value, expected_column_set,",
    [
        (OrderedDict([("fields", [{"name": "Id"}])]), ["Id"]),
        (
            OrderedDict([("fields", [{"name": "Id"}, {"name": "ColumnName1"}, {"name": "ColumnName2"}])]),
            ["Id", "ColumnName1", "ColumnName2"],
        ),
    ],
)
def test_probe_table_columns(mocker, salesforce_handler, describe_return_value, expected_column_set):
    """Mock the API's response, and test that the data structure is as expected"""
    mocker.patch.object(
        salesforce_handler.client.table,
        "describe",
        return_value=describe_return_value,
    )

    assert salesforce_handler.probe_table_columns("table") == expected_column_set

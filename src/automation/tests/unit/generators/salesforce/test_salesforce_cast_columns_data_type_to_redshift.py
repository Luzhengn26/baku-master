# Python Standard Library
from unittest.mock import MagicMock

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.salesforce.salesforce_data_source import SalesforceDataSource


@pytest.fixture
def salesforce_data_source():
    # Mock logger to avoid actual logging during tests
    mock_logger = MagicMock()
    return SalesforceDataSource(table_name="TestTable", logger=mock_logger)


@pytest.mark.parametrize(
    "column_data, expected",
    [
        ({"column_name": "test_column_name", "source_column_type": "xsd:string", "column_length": 100}, "VARCHAR(130)"),
        ({"column_name": "test_column_name", "source_column_type": "tns:id", "column_length": 200}, "VARCHAR(260)"),
        ({"column_name": "test_column_name", "source_column_type": "xsd:boolean", "column_length": 0}, "BOOLEAN"),
        ({"column_name": "test_column_name", "source_column_type": "xsd:double", "column_length": 0}, "FLOAT"),
        ({"column_name": "test_column_name", "source_column_type": "xsd:int", "column_length": 0}, "INT"),
        ({"column_name": "test_column_name", "source_column_type": "xsd:date", "column_length": 0}, "DATE"),
        (
            {"column_name": "test_column_name", "source_column_type": "xsd:datetime", "column_length": 0},
            "TIMESTAMP WITH TIME ZONE",
        ),
        (
            {"column_name": "test_column_name", "source_column_type": "unknown_type", "column_length": 0},
            "VARCHAR(10000)",
        ),
        (
            {"column_name": "test_column_name", "source_column_type": "xsd:string", "column_length": 10000},
            "VARCHAR(10000)",
        ),
        (
            {"column_name": "test_column_name", "source_column_type": "xsd:string", "column_length": 8000},
            "VARCHAR(10000)",
        ),
    ],
)
def test_salesforce_cast_column_data_type_to_redshift(salesforce_data_source, column_data, expected):
    result = salesforce_data_source.cast_column_data_type_to_redshift(column_data)
    assert result == expected

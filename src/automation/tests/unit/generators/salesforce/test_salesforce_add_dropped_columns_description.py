# Python Standard Library

# Python Standard Library
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.salesforce.salesforce_data_source import SalesforceDataSource
from automation.generators.salesforce.salesforce_pipeline_generator import SalesforcePipelineGenerator


@pytest.mark.parametrize(
    ("columns_data", "expected_columns_data", "dropped_columns"),
    [
        (
            [
                {
                    "column_name": "ApiVersion",
                    "column_alias": "api_version",
                    "column_type": "VARCHAR(50)",
                    "source_column_type": "xsd:string",
                    "column_default": None,
                    "column_indent": 42,
                },
                {
                    "column_name": "Sequence",
                    "column_alias": "sequence",
                    "column_type": "INT",
                    "source_column_type": "xsd:int",
                    "column_default": None,
                    "column_indent": 42,
                },
            ],
            [
                {
                    "column_name": "ApiVersion",
                    "column_alias": "api_version",
                    "column_type": "VARCHAR(50)",
                    "source_column_type": "xsd:string",
                    "column_default": None,
                    "column_indent": 42,
                },
                {
                    "column_name": "Sequence",
                    "column_alias": "sequence",
                    "column_type": "INT",
                    "source_column_type": "xsd:int",
                    "column_default": None,
                    "column_indent": 42,
                    "column_description": "Sequence number",
                },
            ],
            ["ApiVersion", "Sequence"],
        ),
    ],
)
@patch(
    "automation.generators.salesforce.salesforce_pipeline_generator.SalesforcePipelineGenerator.complete_set_of_target_columns",
    new_callable=PropertyMock,
)
def test_salesforce_add_dropped_columns_description(
    mocked_complete_set_of_target_columns,
    salesforce_generator_unit_test_pipeline,
    columns_data,
    expected_columns_data,
    dropped_columns,
):
    mocked_complete_set_of_target_columns.return_value = columns_data

    salesforce_pipeline_generator = SalesforcePipelineGenerator(
        data_source=SalesforceDataSource(table_name="test_table"),
    )

    salesforce_pipeline_generator.pipeline = salesforce_generator_unit_test_pipeline
    salesforce_pipeline_generator.dropped_columns = dropped_columns

    salesforce_pipeline_generator.add_dropped_columns_description(columns_data)

    assert columns_data == expected_columns_data

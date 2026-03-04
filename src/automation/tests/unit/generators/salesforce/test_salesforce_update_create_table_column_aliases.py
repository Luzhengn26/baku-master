# Python Standard Library

# Python Standard Library
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.salesforce.salesforce_data_source import SalesforceDataSource
from automation.generators.salesforce.salesforce_pipeline_generator import SalesforcePipelineGenerator


@pytest.mark.parametrize(
    ("column_data", "expected_column_data"),
    [
        (
            [
                {
                    "column_name": "LogFile",
                    "column_alias": "log_file",
                    "column_type": "INT",
                    "source_column_type": "xsd:int",
                    "column_default": None,
                    "column_indent": 42,
                    "column_description": "Log File",
                },
                {
                    "column_name": "Log_File",
                    "column_alias": "log_file",
                    "column_type": "INT",
                    "source_column_type": "xsd:int",
                    "column_default": None,
                    "column_indent": 42,
                    "column_description": "Log File",
                },
            ],
            [
                {
                    "column_name": "LogFile",
                    "column_alias": "log_file",
                    "column_type": "INT",
                    "source_column_type": "xsd:int",
                    "column_default": None,
                    "column_indent": 42,
                    "column_description": "Log File",
                },
                {
                    "column_name": "Log_File",
                    "column_alias": "log_file#Log_File",
                    "column_type": "INT",
                    "source_column_type": "xsd:int",
                    "column_default": None,
                    "column_indent": 42,
                    "column_description": "Log File",
                },
            ],
        ),
        (
            [
                {
                    "column_name": "LogFile",
                    "column_alias": "log_file",
                    "column_type": "INT",
                    "source_column_type": "xsd:int",
                    "column_default": None,
                    "column_indent": 42,
                    "column_description": "Log File",
                },
                {
                    "column_name": "Log_File_Something",
                    "column_alias": "log_file_something",
                    "column_type": "INT",
                    "source_column_type": "xsd:int",
                    "column_default": None,
                    "column_indent": 42,
                    "column_description": "Log File Something",
                },
            ],
            [
                {
                    "column_name": "LogFile",
                    "column_alias": "log_file",
                    "column_type": "INT",
                    "source_column_type": "xsd:int",
                    "column_default": None,
                    "column_indent": 42,
                    "column_description": "Log File",
                },
                {
                    "column_name": "Log_File_Something",
                    "column_alias": "log_file_something",
                    "column_type": "INT",
                    "source_column_type": "xsd:int",
                    "column_default": None,
                    "column_indent": 42,
                    "column_description": "Log File Something",
                },
            ],
        ),
    ],
)
@patch(
    "automation.generators.salesforce.salesforce_pipeline_generator.SalesforcePipelineGenerator.complete_set_of_target_columns",
    new_callable=PropertyMock,
)
def test_salesforce_update_create_table_column_aliases(
    mocked_complete_set_of_target_columns, salesforce_generator_unit_test_pipeline, column_data, expected_column_data
):
    mocked_complete_set_of_target_columns.return_value = column_data

    salesforce_pipeline_generator = SalesforcePipelineGenerator(
        data_source=SalesforceDataSource(table_name="test_table"),
    )

    salesforce_pipeline_generator.pipeline = salesforce_generator_unit_test_pipeline

    salesforce_pipeline_generator.update_create_table_column_aliases()

    assert column_data == expected_column_data

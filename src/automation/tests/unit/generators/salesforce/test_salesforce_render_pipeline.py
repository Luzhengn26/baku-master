# Python Standard Library
import tempfile
from pathlib import Path
from unittest.mock import patch

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from automation.generators.salesforce import SalesforceDataSource, SalesforcePipelineGenerator


@patch("automation.generators.salesforce.SalesforceDataSource.source_exists", return_value=True)
@patch("automation.generators.salesforce.SalesforceDataSource.get_fetch_column")
@patch("automation.generators.salesforce.SalesforceDataSource.get_primary_key_columns")
@patch("automation.generators.salesforce.SalesforceDataSource.get_columns")
@pytest.mark.parametrize(
    "source_columns, source_primary_keys, fetch_column, expected_pipeline_filename",
    [
        (
            [
                {
                    "column_name": "test_column_a",
                    "column_alias": "test_column_a",
                    "column_description": "This is a test column A",
                },
                {
                    "column_name": "test_column_b",
                    "column_alias": "test_column_b",
                    "column_description": "This is a test column B",
                },
                {
                    "column_name": "test_column_c",
                    "column_alias": "test_column_c",
                    "column_description": "@This is a test column C which's weird chars!",
                },
            ],
            ["test_column_a", "test_column_b"],
            "sysmodstamp",
            "salesforce_pipeline.yaml",
        ),
    ],
)
def test_salesforce_render_pipeline(
    mock_get_columns,
    mock_get_primary_key_columns,
    mock_get_fetch_column,
    patched_source_exists,
    salesforce_unit_tests_path,
    source_columns,
    source_primary_keys,
    fetch_column,
    expected_pipeline_filename,
):
    with tempfile.TemporaryDirectory(dir=salesforce_unit_tests_path) as repo_dir:
        mock_get_columns.return_value = source_columns
        mock_get_primary_key_columns.return_value = source_primary_keys
        mock_get_fetch_column.return_value = fetch_column

        salesforce_data_source = SalesforcePipelineGenerator(
            data_source=SalesforceDataSource(table_name="test_table"),
            pipeline_owner_email="test@test.test",
            region="test_region",
        )

        output_file_path = Path(repo_dir, expected_pipeline_filename)

        salesforce_data_source.render_pipeline(output_file_path=output_file_path)

        expected_pipeline_yaml_file_path = Path(
            Path(__file__).parent,
            "expectations",
            "test_salesforce_render_pipeline",
            expected_pipeline_filename,
        )

        with open(expected_pipeline_yaml_file_path, "r", encoding="utf-8") as f:
            expected_pipeline = yaml.safe_load(f)

        with open(output_file_path, "r", encoding="utf-8") as f:
            output_pipeline = yaml.safe_load(f)

        assert expected_pipeline == output_pipeline

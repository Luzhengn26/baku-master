# Python Standard Library
from pathlib import Path
from unittest.mock import patch

# Third Party Dependencies
import yaml

# Baku Dependencies
from automation.generators.salesforce.salesforce_data_source import SalesforceDataSource
from automation.generators.salesforce.salesforce_pipeline_generator import SalesforcePipelineGenerator


def test_salesforce_add_new_columns_to_view():

    salesforce_pipeline_generator = SalesforcePipelineGenerator(
        data_source=SalesforceDataSource(table_name="test_table"),
    )

    fixture_pipeline_yaml_file_path = Path(
        Path(__file__).parent,
        "fixtures",
        "test_salesforce_add_new_columns_to_view",
        "pipeline.yaml",
    )

    with open(fixture_pipeline_yaml_file_path, "r", encoding="utf-8") as f:
        fixture_pipeline = yaml.safe_load(f)

    salesforce_pipeline_generator.pipeline = fixture_pipeline
    salesforce_pipeline_generator.new_columns = [
        "LastName",
    ]

    with patch(
        "automation.generators.abstract_pipeline_generator.AbstractPipelineGenerator.add_new_columns_to_view"
    ) as mock_super_add_new_columns_to_view:
        salesforce_pipeline_generator.add_new_columns_to_view()
        mock_super_add_new_columns_to_view.assert_called_with(new_columns_override=["last_name"])

# Python Standard Library
import filecmp
import tempfile
from pathlib import Path
from unittest.mock import Mock, PropertyMock, patch

# Baku Dependencies
from automation.generators.salesforce import SalesforceDataSource, SalesforcePipelineGenerator


@patch.multiple(
    "automation.generators.salesforce.SalesforceDataSource",
    source_exists=Mock(return_value=True),
    get_columns=Mock(
        return_value=[
            {
                "column_name": "test_column_a",
                "column_alias": "test_column_a",
                "column_type": "BIGINT",
                "column_indent": 11,
            },
            {
                "column_name": "test_column_b",
                "column_alias": "test_column_b",
                "column_type": "VARCHAR(64)",
                "column_indent": 11,
            },
            {
                "column_name": "test_column_c",
                "column_alias": "test_column_c",
                "column_type": "VARCHAR(256)",
                "column_indent": 11,
            },
            {
                "column_name": "test_column_d",
                "column_alias": "test_column_d",
                "column_type": "VARCHAR(128)",
                "column_indent": 11,
            },
            {
                "column_name": "test_column_e",
                "column_alias": "test_column_e",
                "column_type": "TIMESTAMPTZ",
                "column_indent": 11,
            },
            {
                "column_name": "test_column_f",
                "column_alias": "test_column_f",
                "column_type": "VARCHAR",
                "column_indent": 11,
            },
        ]
    ),
)
@patch("automation.generators.AbstractPipelineGenerator.new_columns", new_callable=PropertyMock, return_value=[])
@patch("automation.generators.AbstractPipelineGenerator.dropped_columns", new_callable=PropertyMock, return_value=[])
def test_salesforce_render_table(
    mocked_new_columns,
    mocked_dropped_columns,
    salesforce_unit_tests_path,
):
    with tempfile.TemporaryDirectory(dir=salesforce_unit_tests_path) as repo_dir:
        salesforce_data_source = SalesforcePipelineGenerator(
            data_source=SalesforceDataSource(table_name="test_table"),
        )

        output_file_path = Path(repo_dir, "table.sql.jinja2")

        salesforce_data_source.render_table(output_file_path=output_file_path)

        expected_table_file_path = Path(
            Path(__file__).parent,
            "expectations",
            "test_salesforce_render_table",
            "table.sql.jinja2",
        )

        assert filecmp.cmp(
            expected_table_file_path,
            output_file_path,
        )

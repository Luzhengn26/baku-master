# Python Standard Library
import filecmp
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

# Baku Dependencies
from automation.generators.salesforce import SalesforceDataSource, SalesforcePipelineGenerator


@patch.multiple(
    "automation.generators.salesforce.SalesforceDataSource",
    source_exists=Mock(return_value=True),
    get_columns=Mock(
        return_value=[
            {
                "column_name": "test_column_a",
                "column_alias": "test_column_alias",
                "column_type": "BIGINT",
                "column_indent": 11,
            },
            {
                "column_name": "test_column_b",
                "column_alias": "test_column_alias",
                "column_type": "VARCHAR(64)",
                "column_indent": 11,
            },
            {
                "column_name": "test_column_c",
                "column_alias": "test_column_alias",
                "column_type": "VARCHAR(256)",
                "column_indent": 11,
            },
            {
                "column_name": "test_column_d",
                "column_alias": "test_column_alias",
                "column_type": "VARCHAR(128)",
                "column_indent": 11,
            },
            {
                "column_name": "test_column_e",
                "column_alias": "test_column_alias",
                "column_type": "TIMESTAMPTZ",
                "column_indent": 11,
            },
            {
                "column_name": "test_column_f",
                "column_alias": "test_column_alias",
                "column_type": "VARCHAR",
                "column_indent": 11,
            },
        ]
    ),
)
def test_salesforce_render_views(
    salesforce_unit_tests_path,
):
    with tempfile.TemporaryDirectory(dir=salesforce_unit_tests_path) as repo_dir:
        salesforce_data_source = SalesforcePipelineGenerator(
            data_source=SalesforceDataSource(table_name="test_view"),
        )

        output_file_path = Path(repo_dir, "view.sql.jinja2")

        salesforce_data_source.render_views(output_file_path=output_file_path)

        expected_view_file_path = Path(
            Path(__file__).parent,
            "expectations",
            "test_salesforce_render_views",
            "view.sql.jinja2",
        )

        assert filecmp.cmp(
            expected_view_file_path,
            output_file_path,
        )

# Python Standard Library
import filecmp
import tempfile
from pathlib import Path
from unittest.mock import patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.n26_csv_extracts.tasks.generate_public_view import generate_public_view


@pytest.mark.parametrize(
    "expected_view_file",
    ["public_view_statement.sql.jinja2"],
)
def test_csv_extracts_generate_public_view(logger, integration_tests_root_path, expected_view_file):
    with tempfile.TemporaryDirectory(dir=integration_tests_root_path) as temp_path:
        with patch("automation.n26_csv_extracts.app_root_path", temp_path):

            table_name = "test_report"
            template_params = {
                "entry_type": "n26-csv-extracts",
                "region": "fra",
                "cron_entry": "0 */5 * * *",
                "table_name": "test_report",
                "report_name": "test_report",
                "pipeline_name": "Test_Report",
                "pipeline_owner": "random.person@n26.com",
                "url_regex": "",
                "delimiter": '"\\t"',
                "service_name": "test_service",
                "has_header": "true",
                "raw_columns": ["id", "name"],
                "copy_columns": ["id", "name", "batch_id", "etl_source_file"],
                "column_defs": ["id TEXT", "name TEXT"],
                "sort_keys": "SORTKEY(id)",
                "default_owner": "data_admin",
                "view_readers": ["public"],
            }

        output_public_view_path = generate_public_view(table_name, template_params, temp_path)

        expected_public_view_path = Path(
            Path(__file__).parent,
            "expectations",
            "test_generate_public_view",
            expected_view_file,
        )
        # It should generate the SQL statement to create the public view
        assert filecmp.cmp(
            output_public_view_path,
            expected_public_view_path,
        )

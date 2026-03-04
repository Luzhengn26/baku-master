# Python Standard Library
import filecmp
import tempfile
from pathlib import Path
from unittest.mock import patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.n26_google_sheets.tasks.generate_public_view import generate_public_view


@pytest.mark.parametrize(
    "expected_view_file",
    [
        "public_view_statement.sql.jinja2",
    ],
)
def test_google_sheets_generate_public_view(logger, integration_tests_root_path, expected_view_file):
    with tempfile.TemporaryDirectory(dir=integration_tests_root_path) as temp_path:
        with patch("automation.n26_google_sheets.app_root_path", temp_path):
            table = "tab_1"

            template_params = {
                "entry_type": "n26-google-sheets",
                "region": "fra",
                "tab_name": table,
                "sheet_id": "some-fake-sheet-id",
                "table_name": "table1",
                "pipeline_name": "import_test_report",
                "pipeline_owner": "random.person@n26.com",
                "tab_columns": ["id", "name"],
                "copy_columns": ["id", "name"],
                "column_defs": ["id TEXT", "name TEXT"],
                "sort_keys": "SORTKEY(id)",
            }

        output_public_view_path = generate_public_view(table, template_params, temp_path)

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

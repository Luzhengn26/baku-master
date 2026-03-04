# Python Standard Library
import tempfile
from pathlib import Path

# Third Party Dependencies
import yaml

# Baku Dependencies
from automation.utils import generate_pipeline_config


def test_google_sheets_generate_pipeline_config(logger, integration_tests_root_path):
    with tempfile.TemporaryDirectory(dir=integration_tests_root_path) as temp_path:
        path_params = {
            "sub_directory": f"{temp_path}/pipelines",
            "yaml_file": "pipeline",
            "jinja_file": "sql_statement",
            "entry_type": "n26-google-sheets",
        }

        template_params = {
            "entry_type": "n26-google-sheets",
            "region": "fra",
            "cron_entry": "0 */5 * * *",
            "tab_name": "tab_2",
            "sheet_id": "some-fake-sheet-id",
            "table_name": "table2",
            "pipeline_name": "Import_Test_Report_Data",
            "pipeline_owner": "random.person@n26.com",
            "tab_columns": ["id", "name"],
            "copy_columns": ["id", "name"],
            "column_defs": ["id TEXT", "name TEXT"],
            "sortkeys": ["snapshot_time", "id"],
        }

        assets = generate_pipeline_config(path_params, template_params)

        with open(f"{temp_path}/pipelines/pipeline.yaml", encoding="utf-8") as f:
            result_content = yaml.safe_load(f)

        with open(Path(Path(__file__).parent / "fixtures/expectations/pipeline.yaml"), encoding="utf-8") as f:
            expected_content = yaml.safe_load(f)

        assert assets == {
            "pipeline_directory": f"{temp_path}/pipelines",
            "pipeline_config": f"{temp_path}/pipelines/pipeline.yaml",
            "table_ddl": f"{temp_path}/pipelines/sql_statement.sql.jinja2",
        }
        assert result_content == expected_content

# Python Standard Library
import tempfile
import textwrap

# Third Party Dependencies
import pytest
from conftest import load_fixture

# Baku Dependencies
from automation.utils import generate_pipeline_config


@pytest.mark.parametrize(
    "expected_result",
    [
        load_fixture("expectations/create_table.sql"),
    ],
)
def test_google_sheets_generate_table_statement(logger, integration_tests_root_path, expected_result):
    with tempfile.TemporaryDirectory(dir=integration_tests_root_path) as temp_path:
        path_params = {
            "sub_directory": f"{temp_path}/pipelines",
            "yaml_file": "pipeline",
            "jinja_file": "sql_statement",
            "entry_type": "n26-google-sheets",
        }

        template_params = {
            "entry_type": "n26-google-sheets",
            "region": "eu",
            "tab_name": "tab_3",
            "sheet_id": "some-fake-sheet-id",
            "table_name": "table3",
            "pipeline_name": "import_test_report",
            "tab_columns": ["snapshot_time", "id", "name", "batch_id"],
            "copy_columns": ["snapshot_time", "id", "name", "batch_id"],
            "sort_keys": "COMPOUND SORTKEY(snapshot_time, id)",
            "column_defs": [
                "snapshot_time          TIMESTAMP",
                "id                     TEXT",
                "name                   TEXT",
                "batch_id               VARCHAR(256) NOT NULL",
                "etl_updated            TIMESTAMP WITH TIME ZONE DEFAULT SYSDATE NOT NULL",
            ],
        }

        assets = generate_pipeline_config(path_params, template_params)
        with open(f"{temp_path}/pipelines/sql_statement.sql.jinja2") as file:
            result_content = file.read()

        assert assets == {
            "pipeline_directory": f"{temp_path}/pipelines",
            "pipeline_config": f"{temp_path}/pipelines/pipeline.yaml",
            "table_ddl": f"{temp_path}/pipelines/sql_statement.sql.jinja2",
        }
        assert (
            textwrap.dedent(result_content).replace("\n", "").strip()
            == textwrap.dedent(expected_result).replace("\n", "").strip()
        )

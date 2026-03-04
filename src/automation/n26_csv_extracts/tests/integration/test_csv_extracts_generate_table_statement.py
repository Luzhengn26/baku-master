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
def test_csv_extracts_generate_table_statement(logger, integration_tests_root_path, expected_result):
    with tempfile.TemporaryDirectory(dir=integration_tests_root_path) as temp_path:
        path_params = {
            "sub_directory": f"{temp_path}/pipelines",
            "yaml_file": "pipeline",
            "jinja_file": "sql_statement",
            "entry_type": "n26-csv-extracts",
        }

        template_params = {
            "entry_type": "n26-csv-extracts",
            "cron_entry": "0 */5 * * *",
            "table_name": "test_report",
            "report_name": "test_report",
            "pipeline_name": "Test_Report",
            "url_regex": "",
            "delimiter": '"\\t"',
            "service_name": "test_service",
            "has_header": True,
            "raw_columns": ["id", "name"],
            "copy_columns": ["id", "name"],
            "column_defs": [
                "id              VARCHAR(4000)",
                "name            VARCHAR(4000)",
                "batch_id        VARCHAR(36) NOT NULL",
                "etl_source_file VARCHAR(256)",
                "etl_updated     TIMESTAMP WITH TIME ZONE DEFAULT SYSDATE NOT NULL",
            ],
            "sort_keys": "SORTKEY(id)",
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

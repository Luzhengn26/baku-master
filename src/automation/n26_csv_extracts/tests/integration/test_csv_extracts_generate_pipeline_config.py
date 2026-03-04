# Python Standard Library
import os
import tempfile
import textwrap

# Third Party Dependencies
import pytest
from conftest import load_fixture

# Baku Dependencies
from automation.utils import generate_pipeline_config


@pytest.mark.parametrize(
    "expected_content",
    [
        load_fixture("expectations/pipeline.yaml"),
    ],
)
def test_csv_extracts_generate_pipeline_config(logger, integration_tests_root_path, expected_content):
    with tempfile.TemporaryDirectory(dir=integration_tests_root_path) as temp_path:
        path_params = {
            "sub_directory": f"{temp_path}/pipelines",
            "yaml_file": "pipeline",
            "jinja_file": "create_test_report_table",
            "entry_type": "n26-csv-extracts",
        }

        template_params = {
            "entry_type": "n26-csv-extracts",
            "region": "fra",
            "cron_entry": "0 */5 * * *",
            "table_name": "test_report",
            "pipeline_name": "Import_Test_Report_Data",
            "pipeline_owner": "random.person@n26.com",
            "url_regex": "'.*/test_report_\\d{8}.csv$'",
            "delimiter": "\\t",
            "service_name": "test_service",
            "has_header": "true",
            "raw_columns": ["id", "name"],
            "copy_columns": ["id", "name", "batch_id", "etl_source_file"],
            "column_defs": ["id TEXT", "name TEXT"],
            "sort_keys": "SORTKEY(id)",
            "s3_file_url": "s3:/n26-etl/@data_services/test_report/test_report_\\d{8}.csv",
            "jinja_file": "create_test_report_table",
        }

        assets = generate_pipeline_config(path_params, template_params)
        with open(f"{temp_path}/pipelines/pipeline.yaml") as file:
            result_content = file.read()

        assert assets == {
            "pipeline_directory": path_params["sub_directory"],
            "pipeline_config": os.path.join(path_params["sub_directory"], path_params["yaml_file"] + ".yaml"),
            "table_ddl": os.path.join(path_params["sub_directory"], path_params["jinja_file"] + ".sql.jinja2"),
        }
        assert textwrap.dedent(result_content) == textwrap.dedent(expected_content)

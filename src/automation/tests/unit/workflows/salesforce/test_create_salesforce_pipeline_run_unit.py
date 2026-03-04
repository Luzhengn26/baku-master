# Python Standard Library
import filecmp
import tempfile
from pathlib import Path
from unittest.mock import patch

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from automation.generators.salesforce import SalesforceDataSource, SalesforcePipelineGenerator
from automation.workflows import CreatePipelineWorkflow


@pytest.mark.parametrize(
    "table_name, source_columns, source_primary_keys, fetch_column, expected_files",
    [
        (
            "test_table",
            [
                {
                    "column_name": "test_column_a",
                    "column_alias": "test_column_a",
                    "column_type": "BIGINT",
                    "column_indent": 11,
                    "column_description": "This is a test column A",
                },
                {
                    "column_name": "test_column_b",
                    "column_alias": "test_column_b",
                    "column_type": "VARCHAR(64)",
                    "column_indent": 11,
                    "column_description": "This is a test column B",
                },
                {
                    "column_name": "test_column_c",
                    "column_alias": "test_column_c",
                    "column_type": "VARCHAR(256)",
                    "column_indent": 11,
                    "column_description": "@This is a test column C which's weird chars!",
                },
                {
                    "column_name": "test_column_d",
                    "column_alias": "test_column_d",
                    "column_type": "VARCHAR(128)",
                    "column_indent": 11,
                    "column_description": "This is a test column D",
                },
                {
                    "column_name": "test_column_e",
                    "column_alias": "test_column_e",
                    "column_type": "TIMESTAMPTZ",
                    "column_indent": 11,
                    "column_description": "This is a test column E",
                },
                {
                    "column_name": "test_column_f",
                    "column_alias": "test_column_f",
                    "column_type": "VARCHAR",
                    "column_indent": 11,
                    "column_description": "This is a test column F",
                },
            ],
            ["test_column_a"],
            "SystemModstamp",
            {
                "pipeline_filename": "salesforce-test-table.yaml",
                "table_filename": "create_salesforce_test_table_table.sql.jinja2",
                "public_view": "create_public_salesforce_test_table_view.sql.jinja2",
            },
        ),
    ],
)
@patch("automation.generators.salesforce.SalesforcePipelineGenerator.pipeline_exists", return_value=False)
@patch("automation.generators.salesforce.SalesforcePipelineGenerator.source_exists", return_value=True)
@patch("automation.generators.salesforce.SalesforceDataSource.get_fetch_column")
@patch("automation.generators.salesforce.SalesforceDataSource.get_primary_key_columns")
@patch("automation.generators.salesforce.SalesforceDataSource.get_columns")
def test_create_salesforce_pipeline_run_unit(
    mock_get_columns,
    mock_get_primary_key_columns,
    mock_get_fetch_column,
    patched_source_exists,
    patched_pipeline_exists,
    salesforce_workflows_unit_tests_path,
    mock_github_repo,
    table_name,
    source_columns,
    source_primary_keys,
    fetch_column,
    expected_files,
):
    mock_get_columns.return_value = source_columns
    mock_get_primary_key_columns.return_value = source_primary_keys
    mock_get_fetch_column.return_value = fetch_column

    with tempfile.TemporaryDirectory(dir=salesforce_workflows_unit_tests_path) as test_dir:
        mock_github_repo.repo_path = Path(test_dir)

        # Mock the SalesforcePipelineGenerator
        mock_pipeline_generator = SalesforcePipelineGenerator(
            data_source=SalesforceDataSource(table_name=table_name),
            pipeline_owner_email="test@test.test",
            root_path=mock_github_repo.repo_path,
        )

        # And use the mocked SalesforcePipelineGenerator in the workflow
        create_salesforce_workflow = CreatePipelineWorkflow(
            pipeline_generator=mock_pipeline_generator,
            baku_repo=mock_github_repo,
            requester_email="test@test.test",
            related_jira_ticket="ABC-123",
        )

        create_salesforce_workflow.run()

        expectations_path = Path(
            salesforce_workflows_unit_tests_path,
            "expectations",
            "test_create_salesforce_pipeline_run",
            "pipelines",
            "salesforce",
            "test-table",
        )

        with open(
            Path(test_dir, create_salesforce_workflow.pipeline_generator.pipeline_yaml_file_path),
            "r",
            encoding="utf-8",
        ) as f:
            output_pipeline = yaml.safe_load(f)

            with open(Path(expectations_path, expected_files["pipeline_filename"]), "r", encoding="utf-8") as f:
                expected_pipeline = yaml.safe_load(f)

                # Assert that the pipeline yaml file is as expected
                assert output_pipeline == expected_pipeline

                # Assert that the table ddl file is as expected
                assert filecmp.cmp(
                    Path(test_dir, create_salesforce_workflow.pipeline_generator.table_file_path),
                    Path(expectations_path, expected_files["table_filename"]),
                ), "Comparison of the table failed"

                # Assert that the view ddl file is as expected
                assert filecmp.cmp(
                    Path(test_dir, create_salesforce_workflow.pipeline_generator.view_file_path),
                    Path(expectations_path, expected_files["public_view"]),
                ), "Comparison of the public view failed"

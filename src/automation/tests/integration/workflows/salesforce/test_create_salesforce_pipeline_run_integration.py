# Python Standard Library
import filecmp
import tempfile
from pathlib import Path
from unittest.mock import patch

# Third Party Dependencies
import yaml

# Baku Dependencies
from automation.generators.salesforce import SalesforceDataSource, SalesforcePipelineGenerator
from automation.workflows import CreatePipelineWorkflow


@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource.source_exists", return_value=True)
@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource._probe_salesforce_columns")
def test_create_salesforce_pipeline_run_integration(
    mocked_probe_salesforce_columns,
    mocked_source_exists,
    mock_salesforce_describe_response,
    salesforce_workflows_integration_tests_path,
    mock_github_repo,
    table_name="user",
    requester_email="john@doe.com",
    pipeline_owner_email="john@doe.com",
    related_jira_ticket="ABC-123",
):
    mocked_probe_salesforce_columns.return_value = mock_salesforce_describe_response
    with tempfile.TemporaryDirectory(dir=salesforce_workflows_integration_tests_path) as repo_dir:

        mock_github_repo.repo_path = Path(
            repo_dir,
        )

        # Define the SalesforcePipelineGenerator
        pipeline_generator = SalesforcePipelineGenerator(
            data_source=SalesforceDataSource(
                table_name=table_name,
            ),
            pipeline_owner_email=pipeline_owner_email,
            root_path=mock_github_repo.repo_path,
        )

        # Define the CreatePipelineWorkflow with the relevant mocked attributes
        salesforce_workflow = CreatePipelineWorkflow(
            pipeline_generator=pipeline_generator,
            baku_repo=mock_github_repo,
            requester_email=requester_email,
            related_jira_ticket=related_jira_ticket,
        )

        salesforce_workflow.run()

        # Check that the pipeline folder has been created
        assert salesforce_workflow.pipeline_generator.pipeline_folder_path.exists()

        # Make sure that the output pipeline yaml file is as it is expected
        expected_pipeline_yaml_file_path = Path(
            Path(__file__).parent,
            "expectations",
            "test_create_salesforce_pipeline_run_integration",
            "salesforce-user.yaml",
        )

        with open(expected_pipeline_yaml_file_path, "r", encoding="utf-8") as f:
            expected_pipeline = yaml.safe_load(f)

        with open(salesforce_workflow.pipeline_generator.pipeline_yaml_file_path, "r", encoding="utf-8") as f:
            output_pipeline = yaml.safe_load(f)

        assert expected_pipeline == output_pipeline

        # Make sure that the output table ddl file is as it is expected
        expected_table_ddl_file_path = Path(
            Path(__file__).parent,
            "expectations",
            "test_create_salesforce_pipeline_run_integration",
            "create_salesforce_user_table.sql.jinja2",
        )

        assert filecmp.cmp(
            expected_table_ddl_file_path,
            salesforce_workflow.pipeline_generator.table_file_path,
        )

        # Make sure that the output public view ddl file is as it is expected
        expected_table_ddl_file_path = Path(
            Path(__file__).parent,
            "expectations",
            "test_create_salesforce_pipeline_run_integration",
            "create_public_salesforce_user_view.sql.jinja2",
        )

        assert filecmp.cmp(
            expected_table_ddl_file_path,
            salesforce_workflow.pipeline_generator.view_file_path,
        )

        # Make sure that the docs.yaml file was created
        assert salesforce_workflow.pipeline_generator.docs_file.exists()

        # Make sure that the output docs.yaml file is as expected
        expected_docs_file_path = Path(
            Path(__file__).parent,
            "expectations",
            "test_create_salesforce_pipeline_run_integration",
            "docs.yaml",
        )

        with open(expected_docs_file_path, "r", encoding="utf-8") as f:
            expected_docs = yaml.safe_load(f)

        with open(salesforce_workflow.pipeline_generator.docs_file, "r", encoding="utf-8") as f:
            output_docs = yaml.safe_load(f)

        assert expected_docs == output_docs

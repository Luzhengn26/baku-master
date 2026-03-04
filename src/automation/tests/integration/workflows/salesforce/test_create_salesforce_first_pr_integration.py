# Python Standard Library
import filecmp
import tempfile
from pathlib import Path
from shutil import copytree
from unittest.mock import Mock, patch

# Third Party Dependencies
import yaml
from freezegun import freeze_time

# Baku Dependencies
from automation.generators.salesforce import SalesforceDataSource, SalesforcePipelineGenerator

# from automation.workflows import CreatePipelineWorkflow
from automation.workflows.perform_schema_evolution_workflow import PerformSchemaEvolutionWorkflow


@freeze_time("2024-12-31 23:59:59")  # 20241231235959
@patch.multiple(  # Patch methods related to second PR
    "automation.generators.salesforce.SalesforcePipelineGenerator",
    add_new_columns_to_view=Mock(return_value=None),
    pipeline_specific_adjustments=Mock(return_value=None),
    remove_old_set_of_jobs=Mock(return_value=None),
    remove_outdated_jinja_templates=Mock(return_value=None),
    reset_original_pipeline_schedule=Mock(return_value=None),
)
@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource.source_exists", return_value=True)
@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource._probe_salesforce_columns")
def test_create_salesforce_first_pr_integration(
    mocked_probe_salesforce_columns,
    mocked_source_exists,
    mock_salesforce_describe_response_schema_evolution,
    salesforce_workflows_integration_tests_path,
    mock_github_repo,
    table_name="user",
    requester_email="john@doe.com",
    pipeline_owner_email="john@doe.com",
    related_jira_ticket="ABC-123",
):
    mocked_probe_salesforce_columns.return_value = mock_salesforce_describe_response_schema_evolution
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

        fixture_folder = Path(
            salesforce_workflows_integration_tests_path,
            "fixtures",
            "test_create_salesforce_first_pr_integration",
        )

        copytree(
            str(fixture_folder),
            str(pipeline_generator.pipeline_folder_path),
            dirs_exist_ok=True,
        )

        # Define the CreatePipelineWorkflow with the relevant mocked attributes
        salesforce_workflow = PerformSchemaEvolutionWorkflow(
            pipeline_generator=pipeline_generator,
            baku_repo=mock_github_repo,
            requester_email=requester_email,
            related_jira_ticket=related_jira_ticket,
        )

        pipeline_generator.create_pipeline_folder()
        salesforce_workflow.run()

        # Check that the pipeline folder has been created
        assert salesforce_workflow.pipeline_generator.pipeline_folder_path.exists()

        # Make sure that the output pipeline yaml file is as it is expected
        expected_pipeline_yaml_file_path = Path(
            Path(__file__).parent,
            "expectations",
            "test_create_salesforce_first_pr_integration",
            "salesforce-user.yaml",
        )

        with open(expected_pipeline_yaml_file_path, "r", encoding="utf-8") as f:
            expected_pipeline = yaml.safe_load(f)

        with open(salesforce_workflow.pipeline_generator.pipeline_yaml_file_path, "r", encoding="utf-8") as f:
            output_pipeline = yaml.safe_load(f)

        assert expected_pipeline == output_pipeline

        # # Make sure that the output table ddl file is as it is expected
        expected_table_ddl_file_path = Path(
            Path(__file__).parent,
            "expectations",
            "test_create_salesforce_first_pr_integration",
            "create_salesforce_user_20241231235959_table.sql.jinja2",
        )

        assert filecmp.cmp(
            expected_table_ddl_file_path,
            salesforce_workflow.pipeline_generator.table_file_path,
        )

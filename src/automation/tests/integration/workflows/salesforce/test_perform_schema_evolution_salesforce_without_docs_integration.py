# Python Standard Library
import tempfile
from pathlib import Path
from shutil import copytree
from unittest.mock import Mock, PropertyMock, patch

# Third Party Dependencies
import yaml
from freezegun import freeze_time

# Baku Dependencies
from automation.generators.salesforce import SalesforceDataSource, SalesforcePipelineGenerator
from automation.workflows.perform_schema_evolution_workflow import PerformSchemaEvolutionWorkflow


@freeze_time("2024-12-31 23:59:59")  # 20241231235959
@patch.multiple(  # Patch methods related to second PR
    "automation.generators.salesforce.SalesforcePipelineGenerator",
    extract_and_overwrite_original_schedule=Mock(return_value=None),
    add_new_set_of_versioned_jobs=Mock(return_value=None),
    render_table=Mock(return_value=None),
    new_columns=PropertyMock(
        return_value=[
            "SchemaEvolutionUsername",
            "CASESAFEUserID___c",
        ]
    ),
    currently_imported_source_columns=PropertyMock(
        return_value=[
            "Id",
            "Username",
            "LastName",
            "FirstName",
            "MiddleName",
        ]
    ),
)
@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource.source_exists", return_value=True)
@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource._probe_salesforce_columns")
def test_perform_schema_evolution_salesforce_without_docs_integration(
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
    """
    Test schema evolution when docs.yaml file doesn't exist.
    This test verifies that render_docs() is called to create the file.
    """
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

        # Create pipeline folder and copy fixtures without docs.yaml
        pipeline_generator.create_pipeline_folder()

        fixture_folder = Path(
            salesforce_workflows_integration_tests_path,
            "fixtures",
            "test_perform_schema_evolution_salesforce_without_docs_integration",
        )

        copytree(
            str(fixture_folder),
            str(pipeline_generator.pipeline_folder_path),
            dirs_exist_ok=True,
        )

        # Verify docs file doesn't exist before workflow
        assert not pipeline_generator.docs_file.exists()

        # Define the PerformSchemaEvolutionWorkflow with the relevant mocked attributes
        salesforce_workflow = PerformSchemaEvolutionWorkflow(
            pipeline_generator=pipeline_generator,
            baku_repo=mock_github_repo,
            requester_email=requester_email,
            related_jira_ticket=related_jira_ticket,
        )

        pipeline_generator.version = "20241231235959"
        pipeline_generator._original_schedule = "0-59/15 * * * *"

        salesforce_workflow.run()

        # Verify docs file was created
        assert pipeline_generator.docs_file.exists()

        # Make sure that the output docs.yaml file is as expected
        expected_docs_file_path = Path(
            Path(__file__).parent,
            "expectations",
            "test_perform_schema_evolution_salesforce_without_docs_integration",
            "docs.yaml",
        )

        with open(expected_docs_file_path, "r", encoding="utf-8") as f:
            expected_docs = yaml.safe_load(f)

        with open(salesforce_workflow.pipeline_generator.docs_file, "r", encoding="utf-8") as f:
            output_docs = yaml.safe_load(f)

        assert expected_docs == output_docs

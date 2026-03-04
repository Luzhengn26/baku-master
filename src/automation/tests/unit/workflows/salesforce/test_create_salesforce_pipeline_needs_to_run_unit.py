# Python Standard Library
from pathlib import Path

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.salesforce import SalesforceDataSource, SalesforcePipelineGenerator
from automation.workflows import CreatePipelineWorkflow


@pytest.mark.parametrize(
    "table_name, related_jira_ticket, requester_email, expected_exists",
    [
        ("test_table", "ABC-123", "requester@requester.requester", False),
        ("missing_table", "ABC-123", "requester@requester.requester", True),
    ],
)
def test_create_salesforce_pipeline_needs_to_run(
    mock_github_repo,
    salesforce_workflows_unit_tests_path,
    table_name,
    related_jira_ticket,
    requester_email,
    expected_exists,
):

    mock_github_repo.repo_path = Path(
        salesforce_workflows_unit_tests_path, "fixtures", "test_create_salesforce_pipeline_needs_to_run"
    )

    salesforce_pipeline_generator = SalesforcePipelineGenerator(
        data_source=SalesforceDataSource(table_name=table_name),
        root_path=mock_github_repo.repo_path,
    )

    create_salesforce_workflow = CreatePipelineWorkflow(
        pipeline_generator=salesforce_pipeline_generator,
        baku_repo=mock_github_repo,
        related_jira_ticket=related_jira_ticket,
        requester_email=requester_email,
    )

    assert create_salesforce_workflow.needs_to_run() == expected_exists

# Python Standard Library
import tempfile
from pathlib import Path
from shutil import copytree
from unittest import mock

# Third Party Dependencies
import pytest

# Baku Dependencies
from api.logger import get_logger
from automation.generators.audit_logs import ConfigGenerator
from automation.workflows.audit_logs import SetupServiceWorkflow

automation_logger = get_logger("test")


@pytest.mark.parametrize(
    "data_source_name, expected_needs_to_run",
    [
        ("fully_configured", False),
        ("partially_configured", True),
        ("not_configured", True),
        ("sharded_configured", False),
        ("sharded_not_configured", True),
    ],
)
@mock.patch("automation.workflows.audit_logs.SetupServiceWorkflow.__init__", return_value=None)
def test_setup_service_needs_to_run(
    mock_setup_service_workflow_init,
    audit_logs_workflows_unit_tests_path,
    mock_github_repo,
    data_source_name,
    expected_needs_to_run,
):
    with tempfile.TemporaryDirectory(dir=audit_logs_workflows_unit_tests_path) as test_dir:
        copytree(str(audit_logs_workflows_unit_tests_path), str(test_dir), dirs_exist_ok=True)

        fixtures_path = Path(test_dir, "fixtures", "test_setup_service_needs_to_run")
        mock_github_repo.repo_path = fixtures_path

        # Since we initialize the deployments repo in the __init__ we need to mock it and replicate its logic
        setup_service_workflow = SetupServiceWorkflow()
        setup_service_workflow.logger = automation_logger
        setup_service_workflow.deployments_repo = mock_github_repo
        setup_service_workflow.baku_repo = mock_github_repo
        setup_service_workflow.database_name = data_source_name
        setup_service_workflow.related_jira_ticket = "ABC-123"
        setup_service_workflow.requester_email = "test@test.test"
        setup_service_workflow.pipeline_owner_email = "test@test.test"
        setup_service_workflow.logger = automation_logger

        setup_service_workflow.audit_logs_config_generator = ConfigGenerator(
            baku_root_path=mock_github_repo.repo_path,
            deployments_root_path=mock_github_repo.repo_path,
            terraform_root_path=mock_github_repo.repo_path,
            microservice=data_source_name,
        )

        # Assert that the file is as expected
        assert expected_needs_to_run == setup_service_workflow.needs_to_run()

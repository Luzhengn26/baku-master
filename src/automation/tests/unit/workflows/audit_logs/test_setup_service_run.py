# Python Standard Library
import tempfile
from pathlib import Path
from shutil import copytree
from unittest import mock

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from api.logger import get_logger
from automation.generators.audit_logs import ConfigGenerator
from automation.workflows.audit_logs import SetupServiceWorkflow

automation_logger = get_logger("test")


@pytest.mark.parametrize(
    "database, expected_files",
    [
        (
            "test26",
            {
                "baku": {
                    "baku_k8s_credentials_file": Path("configs", "envs_live_fra.yaml"),
                    "service_config_file": Path("configs", "config_live_fra.yaml"),
                },
                "deployments": {
                    "api_k8s_credentials_file": Path("baku-api", "app", "helm", "values-live-fra.yaml"),
                    "scheduler_k8s_credentials_file": Path("baku-scheduler", "app", "helm", "values-live-fra.yaml"),
                },
            },
        ),
        (
            "shardedtest",
            {
                "baku": {
                    "baku_k8s_credentials_file": Path("configs", "envs_live_fra.yaml"),
                    "service_config_file": Path("configs", "config_live_fra.yaml"),
                },
                "deployments": {
                    "api_k8s_credentials_file": Path("baku-api", "app", "helm", "values-live-fra.yaml"),
                    "scheduler_k8s_credentials_file": Path("baku-scheduler", "app", "helm", "values-live-fra.yaml"),
                },
            },
        ),
    ],
)
@mock.patch("automation.workflows.audit_logs.SetupServiceWorkflow.__init__", return_value=None)
def test_setup_service_run(
    mock_setup_service_workflow, audit_logs_workflows_unit_tests_path, mock_github_repo, database, expected_files
):
    with tempfile.TemporaryDirectory(dir=audit_logs_workflows_unit_tests_path) as test_dir:
        copytree(str(audit_logs_workflows_unit_tests_path), str(test_dir), dirs_exist_ok=True)

        fixtures_path = Path(test_dir, "fixtures", "test_setup_service_run")
        # Use scenario-specific expectations for sharded databases, default for others
        expectations_suffix = "_sharded" if database == "shardedtest" else ""
        expectations_path = Path(
            audit_logs_workflows_unit_tests_path, "expectations", f"test_setup_service_run{expectations_suffix}"
        )
        mock_github_repo.repo_path = fixtures_path

        # Since we initialize the deployments repo in the __init__ we need to mock it and replicate its logic
        setup_service_workflow = SetupServiceWorkflow()
        setup_service_workflow.logger = automation_logger

        setup_service_workflow.deployments_repo = mock_github_repo
        setup_service_workflow.baku_repo = mock_github_repo
        setup_service_workflow.database_name = database
        setup_service_workflow.related_jira_ticket = "ABC-123"
        setup_service_workflow.requester_email = "test@test.test"
        setup_service_workflow.pipeline_owner_email = "test@test.test"

        setup_service_workflow.audit_logs_config_generator = ConfigGenerator(
            baku_root_path=mock_github_repo.repo_path,
            deployments_root_path=mock_github_repo.repo_path,
            terraform_root_path=mock_github_repo.repo_path,
            microservice=database,
        )

        setup_service_workflow.run()

        # Check expected files in Baku
        for file_type in expected_files["baku"].keys():
            with open(
                Path(expectations_path, expected_files["baku"][file_type]),
                "r",
                encoding="utf-8",
            ) as f:
                expected_file = yaml.safe_load(f)

            with open(Path(fixtures_path, expected_files["baku"][file_type]), "r", encoding="utf-8") as f:
                output_file = yaml.safe_load(f)

            # Assert that the file is as expected
            assert (
                output_file == expected_file
            ), f"File {expected_files['baku'][file_type]} does not match what's expected"

        # Check expected files in Deployments
        for file_type in expected_files["deployments"].keys():
            with open(
                Path(expectations_path, expected_files["deployments"][file_type]),
                "r",
                encoding="utf-8",
            ) as f:
                expected_file = yaml.safe_load(f)

            with open(Path(fixtures_path, expected_files["deployments"][file_type]), "r", encoding="utf-8") as f:
                output_file = yaml.safe_load(f)

            # Assert that the file is as expected
            assert (
                output_file == expected_file
            ), f"File {expected_files['deployments'][file_type]} does not match what's expected"

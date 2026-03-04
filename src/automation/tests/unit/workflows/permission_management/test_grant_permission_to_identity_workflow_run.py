# Python Standard Library
import tempfile
from pathlib import Path
from shutil import copytree

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from automation.generators.permissions_management import PermissionManagementPipeline
from automation.handlers.redshift.redshift import IdentityType
from automation.logger import get_logger
from automation.models import CheckResult
from automation.workflows.permission_management import GrantPermissionToIdentityWorkflow

test_logger = get_logger("test")


@pytest.mark.parametrize(
    "scenario, identity_name, requested_objects, fixtures_results",
    [
        (
            "grant_one",
            "test_group",
            [
                "has_access.to_this_object",
                "does_not_have_access.to_this_object",
                "public.does_not_count_as_the_schema_is_public",
            ],
            {
                "has_access.to_this_object": [
                    CheckResult(
                        name="Identity does NOT already have access to object",
                        passed=False,
                        description="test_group already has access to has_access.to_this_object",
                    )
                ],
                "does_not_have_access.to_this_object": [
                    CheckResult(
                        name="Identity does NOT already have access to object",
                        passed=True,
                        description="test_group does not have access to does_not_have_access.to_this_object",
                    ),
                    CheckResult(
                        name="Checking if the requested object is NOT a legacy object",
                        passed=True,
                    ),
                    CheckResult(
                        name="Checking if the requested object has some columns NOT exposed in public view",
                        passed=True,
                    ),
                ],
                "public.does_not_count_as_the_schema_is_public": [
                    CheckResult(
                        name="Checking if the requested object is NOT in public schema",
                        passed=False,
                        description="The requested object is already publicly available since it is in public",
                    )
                ],
            },
        )
    ],
)
def test_grant_permission_to_identity_workflow_run(
    mock_redshift,
    mock_github_repo,
    permission_management_workflows_unit_tests_path,
    scenario: str,
    identity_name: str,
    requested_objects: list[str],
    fixtures_results: dict[str, list[CheckResult]],
):

    with tempfile.TemporaryDirectory(dir=permission_management_workflows_unit_tests_path) as repo_dir:

        fixture_folder = Path(
            permission_management_workflows_unit_tests_path,
            "fixtures",
            "test_grant_permission_to_identity_workflow_run",
        )

        copytree(
            str(fixture_folder),
            str(repo_dir),
            dirs_exist_ok=True,
        )

        mock_github_repo.repo_path = Path(repo_dir)

        permission_management_pipeline_pipeline = PermissionManagementPipeline(
            root_path=mock_github_repo.repo_path, logger=test_logger
        )

        grant_permission_to_identity_workflow = GrantPermissionToIdentityWorkflow(
            related_jira_ticket="ABC-123",
            identity_name=identity_name,
            requested_objects=requested_objects,
            permission_pipeline_generator=permission_management_pipeline_pipeline,
            redshift=mock_redshift,
            identity_type=IdentityType.GROUP,
            baku_repo=mock_github_repo,
            bypass_checks=False,
            logger=test_logger,
        )

        grant_permission_to_identity_workflow.checker.results = fixtures_results

        grant_permission_to_identity_workflow.run()

        # Make sure that the output pipeline yaml file is as it is expected
        expectation_permission_pipeline = Path(
            permission_management_workflows_unit_tests_path,
            "expectations",
            "test_grant_permission_to_identity_workflow_run",
            scenario,
            "redshift-manage-groups-tables-eu.yaml",
        )

        with open(expectation_permission_pipeline, "r", encoding="utf-8") as f:
            expected_permission_pipeline = yaml.safe_load(f)

        with open(permission_management_pipeline_pipeline.pipeline_file_path, "r", encoding="utf-8") as f:
            actual_permission_pipeline = yaml.safe_load(f)

        assert actual_permission_pipeline == expected_permission_pipeline

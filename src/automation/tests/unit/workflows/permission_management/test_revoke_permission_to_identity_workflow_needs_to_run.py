# Python Standard Library
from pathlib import Path

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.permissions_management import PermissionManagementPipeline
from automation.logger import get_logger
from automation.models import CheckResult
from automation.workflows.permission_management import RevokePermissionToIdentityWorkflow

test_logger = get_logger("test")


@pytest.mark.parametrize(
    "identity_name, requested_objects,  expected_needs_to_run, expected_results",
    [
        (
            "test_group",
            ["has_access.to_this_object", "does_not_have_access.to_this_object"],
            True,
            {
                "has_access.to_this_object": [
                    CheckResult(
                        name="Identity has access to object",
                        passed=True,
                    )
                ],
                "does_not_have_access.to_this_object": [
                    CheckResult(
                        name="Identity has access to object",
                        passed=False,
                        description="test_group DOES NOT have access to does_not_have_access.to_this_object",
                    )
                ],
            },
        ),
        (
            "test_group",
            ["does_not_have_access.to_this_object", "does_not_have_access.to_this_object_etiher"],
            False,
            {
                "does_not_have_access.to_this_object": [
                    CheckResult(
                        name="Identity has access to object",
                        passed=False,
                        description="test_group DOES NOT have access to does_not_have_access.to_this_object",
                    )
                ],
                "does_not_have_access.to_this_object_etiher": [
                    CheckResult(
                        name="Identity has access to object",
                        passed=False,
                        description="test_group DOES NOT have access to does_not_have_access.to_this_object_etiher",
                    )
                ],
            },
        ),
        (
            "test_group",
            ["has_access.to_this_object", "has_access.to_this_object_as_well"],
            True,
            {
                "has_access.to_this_object": [
                    CheckResult(
                        name="Identity has access to object",
                        passed=True,
                    )
                ],
                "has_access.to_this_object_as_well": [
                    CheckResult(
                        name="Identity has access to object",
                        passed=True,
                    )
                ],
            },
        ),
    ],
)
def test_revoke_permission_to_identity_workflow_needs_to_run(
    mock_github_repo,
    permission_management_workflows_unit_tests_path,
    identity_name: str,
    requested_objects: list[str],
    expected_needs_to_run: bool,
    expected_results: dict[str, list[CheckResult]],
):

    mock_github_repo.repo_path = Path(
        permission_management_workflows_unit_tests_path,
        "fixtures",
        "test_revoke_permission_to_identity_workflow_needs_to_run",
    )

    permission_management_pipeline_pipeline = PermissionManagementPipeline(
        root_path=mock_github_repo.repo_path, logger=test_logger
    )

    revoke_permission_to_identity_workflow = RevokePermissionToIdentityWorkflow(
        related_jira_ticket="ABC-123",
        identity_name=identity_name,
        requested_objects=requested_objects,
        permission_pipeline_generator=permission_management_pipeline_pipeline,
        baku_repo=mock_github_repo,
        logger=test_logger,
    )

    actual_needs_to_run = revoke_permission_to_identity_workflow.needs_to_run()

    assert revoke_permission_to_identity_workflow.checker.results == expected_results
    assert actual_needs_to_run == expected_needs_to_run

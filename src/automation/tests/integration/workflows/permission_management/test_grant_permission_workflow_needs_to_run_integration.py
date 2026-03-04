"""
Integration tests for GrantPermissionToIdentityWorkflow.needs_to_run() method.

These tests verify the three main paths in needs_to_run():
1. IdentityNotDefinedInRedshift - when identity doesn't exist in Redshift
2. NonDefinedIdentityHasAlreadyPermissions - when identity has permissions but not in pipeline
3. at_least_one_requested_object_passed_all_the_checks - normal flow with checks
"""

# Python Standard Library
from pathlib import Path
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.permissions_management import PermissionManagementPipeline
from automation.handlers.redshift.exceptions import IdentityNotDefinedInRedshift
from automation.handlers.redshift.redshift import IdentityType
from automation.logger import get_logger
from automation.workflows.exceptions import NonDefinedIdentityHasAlreadyPermissions
from automation.workflows.permission_management import GrantPermissionToIdentityWorkflow

test_logger = get_logger("test")


def test_needs_to_run_raises_identity_not_defined_in_redshift(
    mock_redshift,
    mock_github_repo,
):
    """
    Test that needs_to_run() raises IdentityNotDefinedInRedshift
    when the identity doesn't exist in Redshift.
    """
    test_dir = Path(__file__).parent
    fixture_folder = (
        test_dir / "fixtures" / "test_grant_permission_workflow_run_integration" / "grant_one_object_to_existing_group"
    )

    # Set up mock GitHub repo path
    mock_github_repo.repo_path = fixture_folder

    # Mock redshift to return False for identity_exists
    mock_redshift.identity_exists = lambda **kwargs: False

    # Create permission management pipeline
    permission_pipeline = PermissionManagementPipeline(root_path=mock_github_repo.repo_path, logger=test_logger)

    # Create the workflow
    workflow = GrantPermissionToIdentityWorkflow(
        related_jira_ticket="TEST-123",
        identity_name="non_existent_group",
        requested_objects=["schema1.table1"],
        permission_pipeline_generator=permission_pipeline,
        redshift=mock_redshift,
        identity_type=IdentityType.GROUP,
        baku_repo=mock_github_repo,
        bypass_checks=False,
        requester_email="test@example.com",
        logger=test_logger,
    )

    # Verify that IdentityNotDefinedInRedshift is raised
    with pytest.raises(IdentityNotDefinedInRedshift) as exc_info:
        workflow.needs_to_run()

    assert "non_existent_group is not defined in Redshift" in str(exc_info.value)


def test_needs_to_run_raises_non_defined_identity_has_already_permissions(
    mock_redshift,
    mock_github_repo,
):
    """
    Test that needs_to_run() raises NonDefinedIdentityHasAlreadyPermissions
    when the identity is not in the pipeline but has non-trivial permissions in Redshift.
    """
    test_dir = Path(__file__).parent
    fixture_folder = (
        test_dir / "fixtures" / "test_grant_permission_workflow_run_integration" / "grant_one_object_to_existing_group"
    )

    # Set up mock GitHub repo path
    mock_github_repo.repo_path = fixture_folder

    # Mock redshift to:
    # 1. Return True for identity_exists (identity exists in Redshift)
    # 2. Return True for identity_has_non_trivial_permissions (has permissions)
    mock_redshift.identity_exists = lambda **kwargs: True
    mock_redshift.identity_has_non_trivial_permissions = lambda **kwargs: True

    # Create permission management pipeline
    permission_pipeline = PermissionManagementPipeline(root_path=mock_github_repo.repo_path, logger=test_logger)

    # Create the workflow with an identity that's NOT in the pipeline
    workflow = GrantPermissionToIdentityWorkflow(
        related_jira_ticket="TEST-123",
        identity_name="legacy_group_not_in_pipeline",
        requested_objects=["schema1.table1"],
        permission_pipeline_generator=permission_pipeline,
        redshift=mock_redshift,
        identity_type=IdentityType.GROUP,
        baku_repo=mock_github_repo,
        bypass_checks=False,
        requester_email="test@example.com",
        logger=test_logger,
    )

    # Verify that NonDefinedIdentityHasAlreadyPermissions is raised
    with pytest.raises(NonDefinedIdentityHasAlreadyPermissions) as exc_info:
        workflow.needs_to_run()

    assert "legacy_group_not_in_pipeline is not defined in the permission pipeline" in str(exc_info.value)
    assert "but already has non-trivial permissions in Redshift" in str(exc_info.value)


def test_needs_to_run_returns_true_when_checks_pass(
    mock_redshift,
    mock_github_repo,
):
    """
    Test that needs_to_run() returns True when at least one requested object passes all checks.
    """
    test_dir = Path(__file__).parent
    fixture_folder = (
        test_dir / "fixtures" / "test_grant_permission_workflow_run_integration" / "grant_one_object_to_existing_group"
    )

    # Set up mock GitHub repo path
    mock_github_repo.repo_path = fixture_folder

    # Mock redshift to:
    # 1. Return True for identity_exists (identity exists in Redshift)
    # 2. Return False for identity_has_non_trivial_permissions (no non-trivial permissions)
    mock_redshift.identity_exists = lambda **kwargs: True
    mock_redshift.identity_has_non_trivial_permissions = lambda **kwargs: False

    # Mock RequestedObject methods to simulate passing checks
    with (
        patch("automation.generators.permissions_management.RequestedObject.exists", return_value=True),
        patch("automation.generators.permissions_management.RequestedObject.has_a_public_view", return_value=False),
        patch(
            "automation.generators.permissions_management.RequestedObject.is_not_legacy",
            new_callable=PropertyMock,
            return_value=True,
        ),
    ):
        # Create permission management pipeline
        permission_pipeline = PermissionManagementPipeline(root_path=mock_github_repo.repo_path, logger=test_logger)

        # Create the workflow with an existing identity from the pipeline
        workflow = GrantPermissionToIdentityWorkflow(
            related_jira_ticket="TEST-123",
            identity_name="existing_group",
            requested_objects=["schema1.new_table"],
            permission_pipeline_generator=permission_pipeline,
            redshift=mock_redshift,
            identity_type=IdentityType.GROUP,
            baku_repo=mock_github_repo,
            bypass_checks=False,
            requester_email="test@example.com",
            logger=test_logger,
        )

        # Verify that needs_to_run returns True
        result = workflow.needs_to_run()

        assert result is True


def test_needs_to_run_returns_false_when_all_checks_fail(
    mock_redshift,
    mock_github_repo,
):
    """
    Test that needs_to_run() returns False when all requested objects fail checks.
    """
    test_dir = Path(__file__).parent
    fixture_folder = (
        test_dir / "fixtures" / "test_grant_permission_workflow_run_integration" / "grant_one_object_to_existing_group"
    )

    # Set up mock GitHub repo path
    mock_github_repo.repo_path = fixture_folder

    # Mock redshift to:
    # 1. Return True for identity_exists (identity exists in Redshift)
    # 2. Return False for identity_has_non_trivial_permissions (no non-trivial permissions)
    mock_redshift.identity_exists = lambda **kwargs: True
    mock_redshift.identity_has_non_trivial_permissions = lambda **kwargs: False

    # Mock RequestedObject methods to simulate failing checks
    with (
        patch("automation.generators.permissions_management.RequestedObject.exists", return_value=False),  # FAIL
        patch("automation.generators.permissions_management.RequestedObject.has_a_public_view", return_value=False),
        patch(
            "automation.generators.permissions_management.RequestedObject.is_not_legacy",
            new_callable=PropertyMock,
            return_value=True,
        ),
    ):
        # Create permission management pipeline
        permission_pipeline = PermissionManagementPipeline(root_path=mock_github_repo.repo_path, logger=test_logger)

        # Create the workflow with an existing identity from the pipeline
        workflow = GrantPermissionToIdentityWorkflow(
            related_jira_ticket="TEST-123",
            identity_name="existing_group",
            requested_objects=["schema1.invalid_table"],
            permission_pipeline_generator=permission_pipeline,
            redshift=mock_redshift,
            identity_type=IdentityType.GROUP,
            baku_repo=mock_github_repo,
            bypass_checks=False,
            requester_email="test@example.com",
            logger=test_logger,
        )

        # Verify that needs_to_run returns False
        result = workflow.needs_to_run()

        assert result is False


def test_needs_to_run_with_new_identity_no_permissions(
    mock_redshift,
    mock_github_repo,
):
    """
    Test that needs_to_run() works correctly for a new identity
    that exists in Redshift but has no permissions and is not in the pipeline.

    This should proceed to checks and return True if checks pass.
    """
    test_dir = Path(__file__).parent
    fixture_folder = test_dir / "fixtures" / "test_grant_permission_workflow_run_integration" / "grant_to_new_group"

    # Set up mock GitHub repo path
    mock_github_repo.repo_path = fixture_folder

    # Mock redshift to:
    # 1. Return True for identity_exists (identity exists in Redshift)
    # 2. Return False for identity_has_non_trivial_permissions (no permissions yet)
    mock_redshift.identity_exists = lambda **kwargs: True
    mock_redshift.identity_has_non_trivial_permissions = lambda **kwargs: False

    # Mock RequestedObject methods to simulate passing checks
    with (
        patch("automation.generators.permissions_management.RequestedObject.exists", return_value=True),
        patch("automation.generators.permissions_management.RequestedObject.has_a_public_view", return_value=False),
        patch(
            "automation.generators.permissions_management.RequestedObject.is_not_legacy",
            new_callable=PropertyMock,
            return_value=True,
        ),
    ):
        # Create permission management pipeline
        permission_pipeline = PermissionManagementPipeline(root_path=mock_github_repo.repo_path, logger=test_logger)

        # Create the workflow with a brand new identity (not in pipeline, no permissions)
        workflow = GrantPermissionToIdentityWorkflow(
            related_jira_ticket="TEST-123",
            identity_name="brand_new_group",
            requested_objects=["schema1.table1"],
            permission_pipeline_generator=permission_pipeline,
            redshift=mock_redshift,
            identity_type=IdentityType.GROUP,
            baku_repo=mock_github_repo,
            bypass_checks=False,
            requester_email="test@example.com",
            logger=test_logger,
        )

        # Verify that needs_to_run returns True (should proceed normally)
        result = workflow.needs_to_run()

        assert result is True

"""
Integration tests for GrantPermissionToIdentityWorkflow.run() method.

These tests verify that the workflow correctly modifies permission pipeline YAML files
when granting permissions to identities.
"""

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
    "scenario, identity_name, requested_objects, check_results, bypass_checks",
    [
        (
            "grant_one_object_to_existing_group",
            "existing_group",
            ["schema1.new_table"],
            {
                "schema1.new_table": [
                    CheckResult(
                        name="Identity does NOT already have access to object",
                        passed=True,
                        description=("existing_group does not have access to " "schema1.new_table"),
                    ),
                    CheckResult(
                        name=("Checking if the requested object is NOT a " "legacy object"),
                        passed=True,
                    ),
                    CheckResult(
                        name=("Checking if the requested object has some columns " "NOT exposed in public view"),
                        passed=True,
                    ),
                ],
            },
            False,
        ),
        (
            "grant_multiple_objects_to_existing_group",
            "existing_group",
            ["schema1.new_table1", "schema2.new_table2", "schema3.new_table3"],
            {
                "schema1.new_table1": [
                    CheckResult(
                        name="Identity does NOT already have access to object",
                        passed=True,
                        description=("existing_group does not have access to " "schema1.new_table1"),
                    ),
                    CheckResult(
                        name=("Checking if the requested object is NOT a " "legacy object"),
                        passed=True,
                    ),
                ],
                "schema2.new_table2": [
                    CheckResult(
                        name="Identity does NOT already have access to object",
                        passed=True,
                        description=("existing_group does not have access to " "schema2.new_table2"),
                    ),
                    CheckResult(
                        name=("Checking if the requested object is NOT a " "legacy object"),
                        passed=True,
                    ),
                ],
                "schema3.new_table3": [
                    CheckResult(
                        name="Identity does NOT already have access to object",
                        passed=True,
                        description=("existing_group does not have access to " "schema3.new_table3"),
                    ),
                    CheckResult(
                        name=("Checking if the requested object is NOT a " "legacy object"),
                        passed=True,
                    ),
                ],
            },
            False,
        ),
        (
            "grant_with_some_rejections",
            "existing_group",
            ["schema1.approved_table", "public.rejected_table"],
            {
                "schema1.approved_table": [
                    CheckResult(
                        name="Identity does NOT already have access to object",
                        passed=True,
                        description=("existing_group does not have access to " "schema1.approved_table"),
                    ),
                    CheckResult(
                        name=("Checking if the requested object is NOT a " "legacy object"),
                        passed=True,
                    ),
                ],
                "public.rejected_table": [
                    CheckResult(
                        name=("Checking if the requested object is NOT in " "public schema"),
                        passed=False,
                        description=("The requested object is already publicly available " "since it is in public"),
                    ),
                ],
            },
            False,
        ),
        (
            "grant_to_new_group",
            "brand_new_group",
            ["schema1.table1"],
            {
                "schema1.table1": [
                    CheckResult(
                        name="Identity does NOT already have access to object",
                        passed=True,
                        description=("brand_new_group does not have access to " "schema1.table1"),
                    ),
                    CheckResult(
                        name=("Checking if the requested object is NOT a " "legacy object"),
                        passed=True,
                    ),
                ],
            },
            False,
        ),
        (
            "grant_bypassed_with_warnings",
            "existing_group",
            ["schema1.good_table", "public.bad_table"],
            {
                "schema1.good_table": [
                    CheckResult(
                        name="Identity does NOT already have access to object",
                        passed=True,
                        description=("existing_group does not have access to " "schema1.good_table"),
                    ),
                ],
                "public.bad_table": [
                    CheckResult(
                        name=("Checking if the requested object is NOT in " "public schema"),
                        passed=False,
                        description=("The requested object is already publicly available " "since it is in public"),
                    ),
                ],
            },
            True,  # Bypass checks
        ),
    ],
)
def test_grant_permission_workflow_run_modifies_pipeline(
    mock_redshift,
    mock_github_repo,
    scenario: str,
    identity_name: str,
    requested_objects: list[str],
    check_results: dict[str, list[CheckResult]],
    bypass_checks: bool,
):
    """
    Integration test for GrantPermissionToIdentityWorkflow.run() method.

    Verifies that the workflow correctly:
    1. Loads the existing permission pipeline YAML file
    2. Adds new permissions to the specified identity
    3. Only adds objects that passed all checks (or all if bypassed)
    4. Maintains alphabetical sorting of tables
    5. Creates the identity section if it doesn't exist
    6. Saves the modified YAML file correctly
    """
    # Get the test directory path
    test_dir = Path(__file__).parent

    with tempfile.TemporaryDirectory(dir=test_dir) as repo_dir:
        # Copy fixture files to temp directory
        fixture_folder = test_dir / "fixtures" / "test_grant_permission_workflow_run_integration" / scenario
        copytree(str(fixture_folder), str(repo_dir), dirs_exist_ok=True)

        # Set up mock GitHub repo path
        mock_github_repo.repo_path = Path(repo_dir)

        # Mock redshift to return False for identity_has_non_trivial_permissions
        # so that new identities can be added
        mock_redshift.identity_has_non_trivial_permissions = lambda **kwargs: False

        # Create permission management pipeline
        permission_pipeline = PermissionManagementPipeline(root_path=mock_github_repo.repo_path, logger=test_logger)

        # Create the workflow
        workflow = GrantPermissionToIdentityWorkflow(
            related_jira_ticket="TEST-123",
            identity_name=identity_name,
            requested_objects=requested_objects,
            permission_pipeline_generator=permission_pipeline,
            redshift=mock_redshift,
            identity_type=IdentityType.GROUP,
            baku_repo=mock_github_repo,
            bypass_checks=bypass_checks,
            requester_email="test.requester@example.com",
            logger=test_logger,
        )

        # Set the check results (simulate what the checker would produce)
        workflow.checker.results = check_results

        # Run the workflow
        result = workflow.run()

        # Verify PR URL is returned
        assert "test_url" in result

        # Load expected pipeline YAML
        expected_pipeline_path = (
            test_dir
            / "expectations"
            / "test_grant_permission_workflow_run_integration"
            / scenario
            / "redshift-provisioned-manage-groups-tables-eu.yaml"
        )

        with open(expected_pipeline_path, "r", encoding="utf-8") as f:
            expected_pipeline = yaml.safe_load(f)

        # Load actual modified pipeline YAML
        with open(permission_pipeline.pipeline_file_path, "r", encoding="utf-8") as f:
            actual_pipeline = yaml.safe_load(f)

        # Compare the pipelines
        assert actual_pipeline == expected_pipeline, f"Pipeline mismatch for scenario: {scenario}"

        # Additional specific assertions based on scenario
        table_mapping = actual_pipeline["jobs"]["manage-permissions"]["params"]["table_mapping"]

        if scenario == "grant_one_object_to_existing_group":
            # Verify the identity exists and has the new table
            assert identity_name in table_mapping
            assert "schema1.new_table" in table_mapping[identity_name]["tables"]

        elif scenario == "grant_multiple_objects_to_existing_group":
            # Verify all approved tables were added
            assert identity_name in table_mapping
            assert "schema1.new_table1" in table_mapping[identity_name]["tables"]
            assert "schema2.new_table2" in table_mapping[identity_name]["tables"]
            assert "schema3.new_table3" in table_mapping[identity_name]["tables"]

        elif scenario == "grant_with_some_rejections":
            # Verify only the approved table was added
            assert identity_name in table_mapping
            assert "schema1.approved_table" in table_mapping[identity_name]["tables"]
            # Rejected table should not be added
            assert "public.rejected_table" not in table_mapping[identity_name]["tables"]

        elif scenario == "grant_to_new_group":
            # Verify new identity was created with the table
            assert identity_name in table_mapping
            assert table_mapping[identity_name]["identity_type"] == "GROUP"
            assert "schema1.table1" in table_mapping[identity_name]["tables"]

        elif scenario == "grant_bypassed_with_warnings":
            # When bypassing, all tables should be added regardless of check results
            assert identity_name in table_mapping
            assert "schema1.good_table" in table_mapping[identity_name]["tables"]
            assert "public.bad_table" in table_mapping[identity_name]["tables"]

        # Verify tables are alphabetically sorted (important for consistency)
        for group_name, group_config in table_mapping.items():
            tables = group_config["tables"]
            assert tables == sorted(tables), f"Tables for {group_name} are not alphabetically sorted"

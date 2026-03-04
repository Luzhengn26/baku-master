# Python Standard Library
from pathlib import Path
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.permissions_management import PermissionManagementPipeline
from automation.handlers.redshift.redshift import IdentityType
from automation.logger import get_logger
from automation.models import CheckResult
from automation.workflows.permission_management import GrantPermissionToIdentityWorkflow

test_logger = get_logger("test")


@pytest.mark.parametrize(
    "identity_name, requested_objects, bypass_checks, object_exists, is_not_legacy, non_legacy_object_name, "
    "has_a_public_view, non_metadata_columns_not_exposed_in_public, expected_needs_to_run, expected_results",
    [
        (
            # Bypassing checks - checks are still run but bypass_checks allows workflow to proceed
            "test_group",
            ["needs_access.to_this_one", "needs_access.to_this_other_one"],
            True,
            [True, True],  # One call per object
            [True, True],  # One call per object
            "does_not.matter",
            [False, False],  # One call per object
            [],
            True,
            {
                "needs_access.to_this_one": [
                    CheckResult(
                        name="Requested object is NOT in redundant schema",
                        passed=True,
                    ),
                    CheckResult(
                        name="Requested object exists",
                        passed=True,
                        description="needs_access.to_this_one does exist",
                    ),
                    CheckResult(
                        name="Requested object is NOT legacy",
                        passed=True,
                    ),
                    CheckResult(
                        name="Requested object has some columns not exposed in public view",
                        passed=True,
                        description="`public.to_this_one` does not exist. Nothing to compare with",
                    ),
                    CheckResult(
                        name="Requested object does not need AE approval",
                        passed=True,
                    ),
                ],
                "needs_access.to_this_other_one": [
                    CheckResult(
                        name="Requested object is NOT in redundant schema",
                        passed=True,
                    ),
                    CheckResult(
                        name="Requested object exists",
                        passed=True,
                        description="needs_access.to_this_other_one does exist",
                    ),
                    CheckResult(
                        name="Requested object is NOT legacy",
                        passed=True,
                    ),
                    CheckResult(
                        name="Requested object has some columns not exposed in public view",
                        passed=True,
                        description="`public.to_this_other_one` does not exist. Nothing to compare with",
                    ),
                    CheckResult(
                        name="Requested object does not need AE approval",
                        passed=True,
                    ),
                ],
            },
        ),
        (
            # Has access to one object, does not have acess to the other object
            # The requested object is legacy
            "test_group",
            ["has_access.to_this_object", "etl_reporting.ast_table_a"],
            False,
            [True, True, True],  # Needed in a list as it will be the side_effect of the method
            [False, True, False],  # Needed in a list as it will be the side_effect of the method
            "etl_reporting.astatium_table_a",
            [True, True, True],  # Needed in a list as it will be the side_effect of the method
            ["some", "columns", "not", "exposed", "in", "public"],
            True,
            {
                "has_access.to_this_object": [
                    CheckResult(
                        name="Identity already has access to object",
                        description="test_group already has access to has_access.to_this_object",
                        passed=False,
                    )
                ],
                "etl_reporting.ast_table_a": [
                    CheckResult(
                        name="Requested object is NOT in redundant schema",
                        passed=True,
                    ),
                    CheckResult(
                        name="Requested object exists",
                        passed=True,
                        description="etl_reporting.ast_table_a does exist",
                    ),
                    CheckResult(
                        name="Requested object is NOT legacy",
                        passed=False,
                        description="Cannot grant permission to legacy object! The non legacy object is `etl_reporting.astatium_table_a`",  # noqa: B950
                    ),
                    CheckResult(
                        name="Requested object has some columns not exposed in public view",
                        passed=True,
                        description="`public.ast_table_a` does not expose the following column(s): `some`, `columns`, `not`, `exposed`, `in`, `public`",  # noqa: B950
                    ),
                    CheckResult(
                        name="Requested object does not need AE approval",
                        passed=True,
                    ),
                ],
                "etl_reporting.astatium_table_a": [
                    CheckResult(
                        name="Requested object is NOT in redundant schema",
                        passed=True,
                    ),
                    CheckResult(
                        name="Requested object exists",
                        passed=True,
                        description="etl_reporting.astatium_table_a does exist",
                    ),
                    CheckResult(
                        name="Requested object is NOT legacy",
                        passed=True,
                    ),
                    CheckResult(
                        name="Requested object has some columns not exposed in public view",
                        passed=True,
                        description="`public.astatium_table_a` does not expose the following column(s): `some`, `columns`, `not`, `exposed`, `in`, `public`",  # noqa: B950
                    ),
                    CheckResult(
                        name="Requested object does not need AE approval",
                        passed=True,
                    ),
                ],
            },
        ),
    ],
)
def test_grant_permission_to_identity_workflow_needs_to_run(
    mock_redshift,
    permission_management_workflows_unit_tests_path: Path,
    identity_name: str,
    requested_objects: list[str],
    bypass_checks: bool,
    object_exists: list[bool],
    is_not_legacy: list[bool],
    non_legacy_object_name: str,
    has_a_public_view: list[bool],
    non_metadata_columns_not_exposed_in_public: list[str],
    expected_needs_to_run: bool,
    expected_results: dict[str, list[CheckResult]],
):
    fixture_permission_pipeline_file_path = Path(
        permission_management_workflows_unit_tests_path,
        "fixtures",
        "test_grant_permission_to_identity_workflow_needs_to_run",
        "permission_pipeline.yaml",
    )

    with (
        patch(
            "automation.generators.permissions_management.PermissionManagementPipeline.pipeline_file_path",
            new_callable=PropertyMock,
            return_value=fixture_permission_pipeline_file_path,
        ),
        # We use side_effect when we need different results
        # in the same method call within the same scenario
        patch(
            "automation.generators.permissions_management.RequestedObject.exists",
            side_effect=object_exists,
        ),
        patch(
            "automation.generators.permissions_management.RequestedObject.has_a_public_view",
            side_effect=has_a_public_view,
        ),
        patch(
            "automation.generators.permissions_management.RequestedObject.is_not_legacy",
            new_callable=PropertyMock,
            side_effect=is_not_legacy,
        ),
        patch(
            "automation.generators.permissions_management.RequestedObject.non_legacy_object_name",
            new_callable=PropertyMock,
            return_value=non_legacy_object_name,
        ),
        patch(
            "automation.generators.permissions_management.RequestedObject.non_metadata_columns_not_exposed_in_public",
            new_callable=PropertyMock,
            return_value=non_metadata_columns_not_exposed_in_public,
        ),
    ):

        permission_management_pipeline_pipeline = PermissionManagementPipeline(root_path=Path(""), logger=test_logger)

        grant_permission_to_identity_workflow = GrantPermissionToIdentityWorkflow(
            related_jira_ticket="ABC-123",
            identity_name=identity_name,
            requested_objects=requested_objects,
            permission_pipeline_generator=permission_management_pipeline_pipeline,
            redshift=mock_redshift,
            identity_type=IdentityType.GROUP,
            baku_repo=None,
            bypass_checks=bypass_checks,
            logger=test_logger,
        )

        actual_needs_to_run = grant_permission_to_identity_workflow.needs_to_run()

        assert actual_needs_to_run == expected_needs_to_run
        assert grant_permission_to_identity_workflow.checker.results == expected_results

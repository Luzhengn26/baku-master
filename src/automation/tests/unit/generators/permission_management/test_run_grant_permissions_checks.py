# Python Standard Library
from pathlib import Path
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.permissions_management import Checker, PermissionManagementPipeline
from automation.logger import get_logger
from automation.models import CheckResult

automation_logger = get_logger("test")


@pytest.mark.parametrize(
    "requested_objects, identity_name, object_exists, is_not_legacy, "
    "non_legacy_object_name, has_a_public_view, non_metadata_columns_not_exposed_in_public, expectation_check_result",
    [
        # Has access to one object, does not have acess to the other object
        # All checks pass for the second object
        (
            ["has_alread_access.to_this_object", "etl_reporting.test_table_a"],
            "test_identity",
            True,
            [True],  # Needed in a list as it will be the side_effect of the method
            "etl_reporting.test_table_a",
            True,
            ["columns", "not", "exposed", "in", "public"],
            {
                "has_alread_access.to_this_object": [
                    CheckResult(
                        name="Identity already has access to object",
                        description="test_identity already has access to has_alread_access.to_this_object",
                        passed=False,
                    )
                ],
                "etl_reporting.test_table_a": [
                    CheckResult(
                        name="Requested object is NOT in redundant schema",
                        passed=True,
                    ),
                    CheckResult(
                        name="Requested object exists",
                        passed=True,
                        description="etl_reporting.test_table_a does exist",
                    ),
                    CheckResult(
                        name="Requested object is NOT legacy",
                        passed=True,
                    ),
                    CheckResult(
                        name="Requested object has some columns not exposed in public view",
                        passed=True,
                        description="`public.test_table_a` does not expose the following column(s): `columns`, `not`, `exposed`, `in`, `public`",  # noqa: B950
                    ),
                    CheckResult(
                        name="Requested object does not need AE approval",
                        passed=True,
                    ),
                ],
            },
        ),
        # Has access to one object, does not have acess to the other object
        # The requested object is legacy
        (
            ["has_alread_access.to_this_object", "etl_reporting.ast_table_a"],
            "test_identity",
            True,
            [False, True],  # Needed in a list as it will be the side_effect of the method
            "etl_reporting.astatium_table_a",
            True,
            ["columns", "not", "exposed", "in", "public"],
            {
                "has_alread_access.to_this_object": [
                    CheckResult(
                        name="Identity already has access to object",
                        description="test_identity already has access to has_alread_access.to_this_object",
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
                        description="`public.ast_table_a` does not expose the following column(s): `columns`, `not`, `exposed`, `in`, `public`",  # noqa: B950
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
                        description="`public.astatium_table_a` does not expose the following column(s): `columns`, `not`, `exposed`, `in`, `public`",  # noqa: B950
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
def test_run_grant_permissions_checks(
    permissions_pipeline_unit_tests_path,
    requested_objects,
    identity_name,
    object_exists,
    is_not_legacy,
    non_legacy_object_name,
    has_a_public_view,
    non_metadata_columns_not_exposed_in_public,
    expectation_check_result,
):
    fixture_permission_pipeline_file_path = Path(
        permissions_pipeline_unit_tests_path,
        "fixtures",
        "test_run_grant_permissions_checks",
        "permission_pipeline.yaml",
    )

    with (
        patch(
            "automation.generators.permissions_management.PermissionManagementPipeline.pipeline_file_path",
            new_callable=PropertyMock,
            return_value=fixture_permission_pipeline_file_path,
        ),
        patch(
            "automation.generators.permissions_management.RequestedObject.exists",
            return_value=object_exists,
        ),
        patch(
            "automation.generators.permissions_management.RequestedObject.has_a_public_view",
            return_value=has_a_public_view,
        ),
        patch(
            "automation.generators.permissions_management.RequestedObject.is_not_legacy",
            new_callable=PropertyMock,
            # Need a side effect here as in the scenario where we have the legacy object,
            # the second time that this method gets called we need a different return value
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

        permission_management_pipeline_pipeline = PermissionManagementPipeline(logger=automation_logger)
        checker = Checker(requested_objects, identity_name, permission_management_pipeline_pipeline, automation_logger)

        assert checker.run_grant_permissions_checks() == expectation_check_result

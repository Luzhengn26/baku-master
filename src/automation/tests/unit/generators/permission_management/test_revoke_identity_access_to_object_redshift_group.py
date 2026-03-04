# Python Standard Library
from pathlib import Path
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from automation.generators.permissions_management import PermissionManagementPipeline
from automation.logger import get_logger

automation_logger = get_logger("test")


@pytest.mark.parametrize(
    "fixture_filename, identity_name, object_name, expectation_filename",
    [
        ("permission_pipeline.yaml", "test_group", "test_schema.test_object_b", "permission_pipeline.yaml"),
    ],
)
def test_revoke_identity_access_to_object_redshift_group(
    permissions_pipeline_unit_tests_path, fixture_filename, identity_name, object_name, expectation_filename
):
    fixture_path = Path(
        permissions_pipeline_unit_tests_path,
        "fixtures",
        "test_revoke_identity_access_to_object_redshift_group",
        fixture_filename,
    )

    with patch(
        "automation.generators.permissions_management.PermissionManagementPipeline.pipeline_file_path",
        new_callable=PropertyMock,
        return_value=fixture_path,
    ) as _:

        permission_management_pipeline = PermissionManagementPipeline()
        permission_management_pipeline.revoke_identity_access_to_object(
            identity_name=identity_name, object_name=object_name
        )

        expectation_path = Path(
            permissions_pipeline_unit_tests_path,
            "expectations",
            "test_revoke_identity_access_to_object_redshift_group",
            expectation_filename,
        )

        with open(expectation_path, "r", encoding="utf-8") as f:
            expectation_permissions = yaml.safe_load(f)

        assert permission_management_pipeline.permissions_pipeline_content == expectation_permissions

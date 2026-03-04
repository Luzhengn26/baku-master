# Python Standard Library
from pathlib import Path
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.permissions_management import PermissionManagementPipeline
from automation.logger import get_logger

automation_logger = get_logger("test")


@pytest.mark.parametrize(
    "filename, identity_name, expectation_entity_exists",
    [
        ("permission_pipeline.yaml", "test_group", True),
        ("permission_pipeline.yaml", "random_missing_group", False),
    ],
)
def test_identity_is_defined_redshift_group(
    permissions_pipeline_unit_tests_path, filename, identity_name, expectation_entity_exists
):
    fixture_path = Path(
        permissions_pipeline_unit_tests_path,
        "fixtures",
        "test_identity_exists_redshift_group",
        filename,
    )

    with patch(
        "automation.generators.permissions_management.PermissionManagementPipeline.pipeline_file_path",
        new_callable=PropertyMock,
        return_value=fixture_path,
    ) as _:

        permission_management_pipeline = PermissionManagementPipeline()

        assert (
            permission_management_pipeline.identity_is_defined(identity_name=identity_name) == expectation_entity_exists
        )

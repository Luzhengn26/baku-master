# Python Standard Library
from pathlib import Path

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.permissions_management import MetabaseFlavor, PermissionManagementPipeline, RedshiftInstance
from automation.logger import get_logger

automation_logger = get_logger("test")


@pytest.mark.parametrize(
    "target_instance, expected_pipeline_file_path",
    [
        (
            RedshiftInstance.PROVISIONED,
            Path(
                "pipelines/maintenance/redshift/security/redshift-provisioned-manage-groups-tables-eu.yaml",
            ),
        ),
        (
            MetabaseFlavor.PROVISIONED,
            Path(
                "pipelines/maintenance/redshift/security/redshift-provisioned-manage-users-tables-eu.yaml",
            ),
        ),
        (
            MetabaseFlavor.BIZOPS,
            Path(
                "pipelines/maintenance/redshift/security/redshift-bizops-manage-users-tables-eu.yaml",
            ),
        ),
        (
            MetabaseFlavor.PRODUCT,
            Path(
                "pipelines/maintenance/redshift/security/redshift-product-manage-users-tables-eu.yaml",
            ),
        ),
        (
            MetabaseFlavor.GENERIC,
            Path(
                "pipelines/maintenance/redshift/security/redshift-generic-manage-users-tables-eu.yaml",
            ),
        ),
        (
            MetabaseFlavor.FINCRIME,
            Path(
                "pipelines/maintenance/redshift/security/redshift-fincrime-manage-users-tables-eu.yaml",
            ),
        ),
        (
            MetabaseFlavor.MARKETING,
            Path("pipelines/maintenance/redshift/security/redshift-marketing-manage-users-tables-eu.yaml"),
        ),
    ],
)
def test_pipeline_file_path(target_instance, expected_pipeline_file_path):

    permission_management_pipeline = PermissionManagementPipeline(
        target_instance=target_instance, logger=automation_logger
    )

    assert permission_management_pipeline.pipeline_file_path == expected_pipeline_file_path

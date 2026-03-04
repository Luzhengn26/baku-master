# Python Standard Library
import tempfile
from pathlib import Path

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs.config_generator_models import Microservice


@pytest.mark.parametrize(
    "scenario, database, expected_keys",
    [
        (
            "sharded_database",
            "sunstone",
            [
                "sunstone0007_provisioned_rds_instance",
                "sunstone0815_provisioned_rds_instance",
                "sunstone1623_provisioned_rds_instance",
            ],
        ),
        (
            "single_shard",
            "testdb",
            ["testdb0003_provisioned_rds_instance"],
        ),
        (
            "no_shards",
            "nonsharded",
            [],
        ),
        (
            "no_terraform_file",
            "missingdb",
            [],
        ),
    ],
)
def test_instance_keys(audit_logs_unit_tests_path, scenario, database, expected_keys):
    """
    Test that test_instance_keys correctly extracts provisioned RDS instance module names
    from Terraform configuration files.
    """
    with tempfile.TemporaryDirectory(dir=audit_logs_unit_tests_path):
        microservice = Microservice(
            name=database,
            terraform_root_path=Path(audit_logs_unit_tests_path, "fixtures", "test_instance_keys", scenario),
        )

        assert microservice.instance_keys == expected_keys

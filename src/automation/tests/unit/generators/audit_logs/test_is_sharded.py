# Python Standard Library
import tempfile
from pathlib import Path

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs.config_generator_models import Microservice


@pytest.mark.parametrize(
    "scenario, database, expected_result",
    [
        ("sharded_database", "sunstone", True),
        ("single_shard", "testdb", True),
        ("no_shards", "nonsharded", False),
        ("no_terraform_file", "missingdb", False),
    ],
)
def test_is_sharded(audit_logs_unit_tests_path, scenario, database, expected_result):
    """
    Test that is_sharded correctly identifies whether a database is sharded
    based on the presence of provisioned_rds_instance modules in Terraform config.
    """
    with tempfile.TemporaryDirectory(dir=audit_logs_unit_tests_path):
        microservice = Microservice(
            name=database,
            terraform_root_path=Path(audit_logs_unit_tests_path, "fixtures", "test_instance_keys", scenario),
        )

        assert microservice.is_sharded == expected_result

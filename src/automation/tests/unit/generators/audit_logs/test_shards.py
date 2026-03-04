# Python Standard Library
import tempfile
from pathlib import Path
from unittest.mock import patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs.config_generator_models import Microservice, Shard


@pytest.mark.parametrize(
    "scenario, database, expected_shards",
    [
        (
            "sharded_database",
            "sunstone",
            [
                Shard(shard_id=0, instance_name="sunstone0007", shard_name="sunstone00"),
                Shard(shard_id=1, instance_name="sunstone0007", shard_name="sunstone01"),
                Shard(shard_id=2, instance_name="sunstone0007", shard_name="sunstone02"),
                Shard(shard_id=3, instance_name="sunstone0007", shard_name="sunstone03"),
                Shard(shard_id=4, instance_name="sunstone0007", shard_name="sunstone04"),
                Shard(shard_id=5, instance_name="sunstone0007", shard_name="sunstone05"),
                Shard(shard_id=6, instance_name="sunstone0007", shard_name="sunstone06"),
                Shard(shard_id=7, instance_name="sunstone0007", shard_name="sunstone07"),
                Shard(shard_id=8, instance_name="sunstone0815", shard_name="sunstone08"),
                Shard(shard_id=9, instance_name="sunstone0815", shard_name="sunstone09"),
                Shard(shard_id=10, instance_name="sunstone0815", shard_name="sunstone10"),
                Shard(shard_id=11, instance_name="sunstone0815", shard_name="sunstone11"),
                Shard(shard_id=12, instance_name="sunstone0815", shard_name="sunstone12"),
                Shard(shard_id=13, instance_name="sunstone0815", shard_name="sunstone13"),
                Shard(shard_id=14, instance_name="sunstone0815", shard_name="sunstone14"),
                Shard(shard_id=15, instance_name="sunstone0815", shard_name="sunstone15"),
                Shard(shard_id=16, instance_name="sunstone1623", shard_name="sunstone16"),
                Shard(shard_id=17, instance_name="sunstone1623", shard_name="sunstone17"),
                Shard(shard_id=18, instance_name="sunstone1623", shard_name="sunstone18"),
                Shard(shard_id=19, instance_name="sunstone1623", shard_name="sunstone19"),
                Shard(shard_id=20, instance_name="sunstone1623", shard_name="sunstone20"),
                Shard(shard_id=21, instance_name="sunstone1623", shard_name="sunstone21"),
                Shard(shard_id=22, instance_name="sunstone1623", shard_name="sunstone22"),
                Shard(shard_id=23, instance_name="sunstone1623", shard_name="sunstone23"),
            ],
        ),
        (
            "single_shard",
            "testdb",
            [
                Shard(shard_id=0, instance_name="testdb0003", shard_name="testdb00"),
                Shard(shard_id=1, instance_name="testdb0003", shard_name="testdb01"),
                Shard(shard_id=2, instance_name="testdb0003", shard_name="testdb02"),
                Shard(shard_id=3, instance_name="testdb0003", shard_name="testdb03"),
            ],
        ),
        (
            "no_shards",
            "nonsharded",
            [],
        ),
    ],
)
def test_shards(audit_logs_unit_tests_path, scenario, database, expected_shards):
    """
    Test that shards correctly parses provisioned RDS instance names
    and generates individual shard names.
    """
    with tempfile.TemporaryDirectory(dir=audit_logs_unit_tests_path):
        microservice = Microservice(
            name=database,
            terraform_root_path=Path(audit_logs_unit_tests_path, "fixtures", "test_instance_keys", scenario),
        )

        assert microservice.shards == expected_shards


@pytest.mark.parametrize(
    "database, mocked_instance_keys, expected_shards",
    [
        (
            "sunstone",
            ["sunstone0007_provisioned_rds_instance", "sunstone0815_provisioned_rds_instance"],
            [
                Shard(shard_id=0, instance_name="sunstone0007", shard_name="sunstone00"),
                Shard(shard_id=1, instance_name="sunstone0007", shard_name="sunstone01"),
                Shard(shard_id=2, instance_name="sunstone0007", shard_name="sunstone02"),
                Shard(shard_id=3, instance_name="sunstone0007", shard_name="sunstone03"),
                Shard(shard_id=4, instance_name="sunstone0007", shard_name="sunstone04"),
                Shard(shard_id=5, instance_name="sunstone0007", shard_name="sunstone05"),
                Shard(shard_id=6, instance_name="sunstone0007", shard_name="sunstone06"),
                Shard(shard_id=7, instance_name="sunstone0007", shard_name="sunstone07"),
                Shard(shard_id=8, instance_name="sunstone0815", shard_name="sunstone08"),
                Shard(shard_id=9, instance_name="sunstone0815", shard_name="sunstone09"),
                Shard(shard_id=10, instance_name="sunstone0815", shard_name="sunstone10"),
                Shard(shard_id=11, instance_name="sunstone0815", shard_name="sunstone11"),
                Shard(shard_id=12, instance_name="sunstone0815", shard_name="sunstone12"),
                Shard(shard_id=13, instance_name="sunstone0815", shard_name="sunstone13"),
                Shard(shard_id=14, instance_name="sunstone0815", shard_name="sunstone14"),
                Shard(shard_id=15, instance_name="sunstone0815", shard_name="sunstone15"),
            ],
        ),
        (
            "testdb",
            ["testdb0000_provisioned_rds_instance"],
            [
                Shard(shard_id=0, instance_name="testdb0000", shard_name="testdb00"),
            ],
        ),
        (
            "myservice",
            ["myservice0911_provisioned_rds_instance"],
            [
                Shard(shard_id=9, instance_name="myservice0911", shard_name="myservice09"),
                Shard(shard_id=10, instance_name="myservice0911", shard_name="myservice10"),
                Shard(shard_id=11, instance_name="myservice0911", shard_name="myservice11"),
            ],
        ),
        (
            "testdb",
            [],
            [],
        ),
    ],
)
def test_shards_with_mocked_keys(database, mocked_instance_keys, expected_shards):
    """
    Test shards using mocked sharded_rds_instance_keys
    to test various edge cases and instance naming patterns.
    """
    with tempfile.TemporaryDirectory() as repo_dir:
        microservice = Microservice(
            name=database,
            terraform_root_path=Path(repo_dir),
        )

        with patch.object(
            microservice,
            "instance_keys",
            mocked_instance_keys,
        ):

            assert microservice.shards == expected_shards

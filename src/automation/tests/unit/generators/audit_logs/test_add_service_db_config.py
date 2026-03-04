# Python Standard Library
import tempfile
from pathlib import Path
from shutil import copytree

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from automation.generators.audit_logs import ConfigGenerator


@pytest.mark.parametrize(
    "scenario, database",
    [
        ("all_new", "testdb"),
        (
            "already_present",
            "fakedb",
        ),
        (
            "sharded_new",
            "shardeddb",
        ),
    ],
)
def test_add_service_db_config(audit_logs_unit_tests_path, scenario, database):
    # Since the method that we are  about to tests appends to existing files,
    #   we need to create a temporary directory and have the mothod wirte those temp files
    with tempfile.TemporaryDirectory(dir=audit_logs_unit_tests_path) as repo_dir:
        copytree(str(audit_logs_unit_tests_path), str(repo_dir), dirs_exist_ok=True)

        # Set terraform_root_path to point to the scenario-specific terraform config
        # For sharded databases, this allows the test to find the rds.tf file
        terraform_root_path = Path(
            repo_dir,
            "fixtures",
            "test_add_service_db_config",
            scenario,
        )

        audit_logs_data_source = ConfigGenerator(
            microservice=database,
            baku_root_path=repo_dir,
            deployments_root_path=repo_dir,
            terraform_root_path=terraform_root_path,
        )
        audit_logs_data_source.service_config_file = Path(
            repo_dir, "fixtures", "test_add_service_db_config", scenario, "config_live_fra.yaml"
        )

        audit_logs_data_source.add_service_db_config()

        expected_file_path = Path(
            audit_logs_unit_tests_path,
            "expectations",
            "test_add_service_db_config",
            scenario,
            "config_live_fra.yaml",
        )

        with open(audit_logs_data_source.service_config_file, "r", encoding="utf-8") as f:
            output_file = yaml.safe_load(f)

        with open(expected_file_path, "r", encoding="utf-8") as f:
            expected_file = yaml.safe_load(f)

        assert output_file == expected_file

# Python Standard Library
import tempfile
from pathlib import Path
from shutil import copytree

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import ConfigGenerator


@pytest.mark.parametrize(
    "scenario, database, expected_check_result",
    [
        ("service_defined", "testdb_3", True),
        ("service_not_defined", "testdb_3", False),
    ],
)
def test__is_service_defined_in_config_file(audit_logs_unit_tests_path, scenario, database, expected_check_result):
    # Since the method that we are  about to tests appends to existing files,
    #   we need to create a temporary directory and have the mothod wirte those temp files
    with tempfile.TemporaryDirectory(dir=audit_logs_unit_tests_path) as repo_dir:
        copytree(str(audit_logs_unit_tests_path), str(repo_dir), dirs_exist_ok=True)

        config_generator = ConfigGenerator(
            microservice=database,
            baku_root_path=Path(repo_dir),
            deployments_root_path=Path(repo_dir),
            terraform_root_path=Path(repo_dir),
        )
        config_generator.service_config_file = Path(
            repo_dir, "fixtures", "test__is_service_defined_in_config_file", scenario, "config_live_fra.yaml"
        )

        is_service_defined_in_config_file = config_generator._is_service_defined_in_config_file()

        assert is_service_defined_in_config_file == expected_check_result

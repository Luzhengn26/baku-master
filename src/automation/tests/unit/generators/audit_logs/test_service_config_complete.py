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
        ("defined_everywhere", "testdb_3", True),
        ("defined_somewhere", "testdb_3", False),
        ("partially_defined", "testdb_3", False),
        ("never_defined", "testdb_3", False),
    ],
)
def test_service_config_complete(audit_logs_unit_tests_path, scenario, database, expected_check_result):
    # Since the method that we are  about to tests appends to existing files,
    #   we need to create a temporary directory and have the mothod wirte those temp files
    with tempfile.TemporaryDirectory(dir=audit_logs_unit_tests_path) as repo_dir:
        copytree(str(audit_logs_unit_tests_path), str(repo_dir), dirs_exist_ok=True)

        config_generator = ConfigGenerator(
            microservice=database,
            baku_root_path=Path(repo_dir, "fixtures", "test_service_config_complete", scenario),
            deployments_root_path=Path(repo_dir, "fixtures", "test_service_config_complete", scenario),
            terraform_root_path=Path(repo_dir, "fixtures", "test_service_config_complete", scenario),
        )

        is_database_configured = config_generator.service_config_complete()

        assert is_database_configured == expected_check_result

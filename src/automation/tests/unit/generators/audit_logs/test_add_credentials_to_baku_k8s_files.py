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
    ],
)
def test_add_credentials_to_baku_k8s_files(audit_logs_unit_tests_path, scenario, database):
    # Since the method that we are  about to tests appends to existing files,
    #   we need to create a temporary directory and have the mothod wirte those temp files
    with tempfile.TemporaryDirectory(dir=audit_logs_unit_tests_path) as repo_dir:
        copytree(str(audit_logs_unit_tests_path), str(repo_dir), dirs_exist_ok=True)

        audit_logs_data_source = ConfigGenerator(
            microservice=database,
            baku_root_path=repo_dir,
            deployments_root_path=repo_dir,
            terraform_root_path=repo_dir,
        )

        audit_logs_data_source.baku_k8s_credentials_file = Path(
            repo_dir, "fixtures", "test_add_credentials_to_baku_k8s_files", scenario, "envs_live_fra.yaml"
        )

        audit_logs_data_source.add_credentials_to_baku_k8s_files()

        files_to_check = {
            audit_logs_data_source.baku_k8s_credentials_file: Path(
                audit_logs_unit_tests_path,
                "expectations",
                "test_add_credentials_to_baku_k8s_files",
                scenario,
                "envs_live_fra.yaml",
            ),
        }

        for output_file_path, expected_file_path in files_to_check.items():
            with open(output_file_path, "r", encoding="utf-8") as f:
                output_file = yaml.safe_load(f)

            with open(expected_file_path, "r", encoding="utf-8") as f:
                expected_file = yaml.safe_load(f)

            assert output_file == expected_file

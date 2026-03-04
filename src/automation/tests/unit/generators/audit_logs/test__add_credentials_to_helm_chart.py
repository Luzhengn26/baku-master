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
    "scenario",
    [
        ("configured"),
        ("not_configured"),
    ],
)
def test__add_credentials_to_helm_chart(audit_logs_unit_tests_path, scenario):
    # Since the method that we are  about to tests appends to existing files,
    #   we need to create a temporary directory and have the mothod wirte those temp files
    with tempfile.TemporaryDirectory(dir=audit_logs_unit_tests_path) as repo_dir:
        copytree(str(audit_logs_unit_tests_path), str(repo_dir), dirs_exist_ok=True)

        config_generator = ConfigGenerator(
            microservice="testdb",
            baku_root_path=repo_dir,
            deployments_root_path=repo_dir,
            terraform_root_path=repo_dir,
        )

        fixture_path = Path(
            repo_dir, "fixtures", "test__add_credentials_to_helm_chart", scenario, "values-live-fra.yaml"
        )

        config_generator._add_credentials_to_helm_chart(fixture_path)

        expectation_path = Path(
            repo_dir,
            "expectations",
            "test__add_credentials_to_helm_chart",
            scenario,
            "values-live-fra.yaml",
        )

        with open(fixture_path, "r", encoding="utf-8") as f:
            output_file = yaml.safe_load(f)

        with open(expectation_path, "r", encoding="utf-8") as f:
            expected_file = yaml.safe_load(f)

        assert output_file == expected_file

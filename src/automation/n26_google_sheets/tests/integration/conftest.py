# Python Standard Library
import logging
import os

# Third Party Dependencies
import pytest
import yaml


@pytest.fixture
def logger():
    return logging.getLogger("test_google_sheets")


@pytest.fixture
def integration_tests_root_path():
    return os.path.dirname(os.path.abspath(__file__))


@pytest.fixture
def setup_maintenance_pipeline():
    def setup(path):
        file = f"{path}/pipelines/maintenance/redshift/public-schema/redshift-manage-public-schema-eu.yaml"
        os.makedirs(os.path.dirname(file), exist_ok=True)

        with open(file, "w") as f:
            yaml.dump({"jobs": {}}, f, allow_unicode=True)

    return setup


def load_fixture(file_name):
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", file_name)) as f:
        return f.read()

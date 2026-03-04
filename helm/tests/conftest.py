# Python Standard Library
import pathlib

# Third Party Dependencies
import pytest


@pytest.fixture
def get_test_pipeline_location():
    return str(pathlib.Path(__file__).absolute().parents[0]) + "/pipelines"


@pytest.fixture
def get_test_cronjob_path():
    return str(pathlib.Path(__file__).absolute().parents[0]) + "/pipelines/debugging-demo.yaml"


@pytest.fixture
def get_test_deployment_path():
    return str(pathlib.Path(__file__).absolute().parents[0]) + "/pipelines/debugging-demo-deployment.yaml"


@pytest.fixture
def get_test_no_schedule_path():
    return str(pathlib.Path(__file__).absolute().parents[0]) + "/pipelines/debugging-demo-no-schedule.yaml"

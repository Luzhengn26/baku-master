# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.db import RDBHandlerInterface


@pytest.fixture
def queued_pipelines():
    return [
        (
            "c2101852-9499-4c7f-be85-577f1d41482d",
            "./pipelines/some/test/pipeline_config.yaml",
            '\'{"run-sql-job": {"limit": 10"}"}\'',
            "data_admin",
            "ec2",
        ),
        (
            "ee49dd33-3620-4960-ad7e-74f5ed238679",
            "./pipelines/some/test/pipeline_config.yaml",
            '\'{"run-sql-job": {"limit": 50"}"}\'',
            "data_admin",
            "kubernetes",
        ),
    ]


@pytest.fixture
def metadata_handler(mocker):
    return mocker.Mock(spec=RDBHandlerInterface)

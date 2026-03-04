# Python Standard Library
import logging
import pathlib
import uuid

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.secrets import SecretsHandlerInterface
from baku.jobs.run_sql_job import RunSqlJob


@pytest.fixture
def metadata_handler(mocker):
    return mocker.Mock(spec=RDBHandlerInterface)


@pytest.fixture
def secrets_handler(mocker):
    return mocker.Mock(spec=SecretsHandlerInterface)


@pytest.fixture
def logger(mocker):
    logger = logging.getLogger("baku.test")
    logger.setLevel(logging.ERROR)

    return logger


@pytest.fixture
def run_sql_job(env_config, secrets_handler, metadata_handler, logger):
    return RunSqlJob(
        name="run_sql_job_test",
        pipeline_id=str(uuid.uuid4()),
        pipeline_name="run_sql_job_test",
        pipeline_lock_key="run_sql_job_test_test",
        params={
            "job_type": "RunSqlJob",
            "depends_on": [],
            "database": {
                "service_name": "test_db_service",
            },
        },
        env_config=env_config,
        secrets_handler=secrets_handler,
        metadata_handler=metadata_handler,
        logger=logger,
        pipeline_base_directory=pathlib.Path(__file__).parent.resolve(),
        id=None,
    )

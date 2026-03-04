# Python Standard Library
import uuid

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.secrets import SecretsHandlerInterface
from baku.jobs.redshift_manage_tables_access_job import RedshiftManageTablesAccessJob


@pytest.fixture
def secrets_handler(mocker):
    return mocker.Mock(spec=SecretsHandlerInterface)


@pytest.fixture
def redshift_dwh(mocker):
    return mocker.Mock(spec=RDBHandlerInterface)


@pytest.fixture
def job_params(mocker):
    return {
        "job_type": "AlterRedshiftTableJob",
        "depends_on": [],
        "redshift": {"type": "service", "service_name": "test_db_service"},
        "params": {},
    }


@pytest.fixture
def manage_table_access_job(mocker, env_config, secrets_handler, metadata_handler, logger):
    return RedshiftManageTablesAccessJob(
        name="manage_table_access_test",
        pipeline_id=str(uuid.uuid4()),
        pipeline_name="manage_table_access_test",
        pipeline_lock_key="manage_table_access_test_test",
        params=None,
        env_config=env_config,
        secrets_handler=secrets_handler,
        metadata_handler=metadata_handler,
        logger=logger,
        pipeline_base_directory="",
        id=None,
    )

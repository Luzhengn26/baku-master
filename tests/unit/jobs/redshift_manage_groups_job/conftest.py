# Python Standard Library
import uuid

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.secrets import SecretsHandlerInterface
from baku.jobs.redshift_manage_groups_job import RedshiftManageGroupsJob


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
def manage_user_groups_job(mocker, env_config, secrets_handler, metadata_handler, logger):
    return RedshiftManageGroupsJob(
        name="manage_user_groups_test",
        pipeline_id=str(uuid.uuid4()),
        pipeline_name="manage_user_groups_test",
        pipeline_lock_key="manage_user_groups_test_test",
        params=None,
        env_config=env_config,
        secrets_handler=secrets_handler,
        metadata_handler=metadata_handler,
        logger=logger,
        pipeline_base_directory="",
        id=None,
    )

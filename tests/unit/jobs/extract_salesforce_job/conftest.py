# Python Standard Library
from uuid import uuid4

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.jobs.extract_salesforce_table_job import ExtractSalesforceTableJob


@pytest.fixture
def extract_salesforce_table_job(mocker, env_config, secrets_handler, metadata_handler, logger):
    return ExtractSalesforceTableJob(
        name="UT pipeline",
        pipeline_id=str(uuid4()),
        pipeline_name="ut_pipeline",
        pipeline_lock_key="ut_pipeline_lock",
        params=None,
        env_config=env_config,
        secrets_handler=secrets_handler,
        metadata_handler=metadata_handler,
        logger=logger,
        pipeline_base_directory="",
        id=None,
    )

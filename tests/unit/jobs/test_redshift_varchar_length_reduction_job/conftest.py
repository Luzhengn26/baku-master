# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.jobs.redshift_varchar_length_monitoring import RedshiftVarcharLengthReductionJob


@pytest.fixture
def redshift_varchar_length_reduction_job(mocker, env_config, secrets_handler, metadata_handler, logger):
    return RedshiftVarcharLengthReductionJob(
        name="varchar_length_monitoring_test",
        pipeline_id="pipeline_12345",
        pipeline_name="varchar_length_monitoring_test_pipeline",
        pipeline_lock_key="varchar_length_monitoring_test_lock",
        params=None,
        env_config=env_config,
        secrets_handler=secrets_handler,
        metadata_handler=metadata_handler,
        logger=logger,
        pipeline_base_directory="",
        id="job_12345",
    )

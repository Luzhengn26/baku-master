# Python Standard Library

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.jobs.extract_kinesis_stream_job import ExtractKinesisStreamJob


@pytest.fixture
def extract_kinesis_job(mocker, env_config, secrets_handler, metadata_handler, logger):
    job = ExtractKinesisStreamJob(
        name="extract_kinesis_job_test",
        pipeline_id="pipeline_12345",
        pipeline_name="extract_kinesis_job_test",
        pipeline_lock_key="extract_kinesis_job_test_lock",
        params=None,
        env_config=env_config,
        secrets_handler=secrets_handler,
        metadata_handler=metadata_handler,
        logger=logger,
        pipeline_base_directory="",
        id="job_12345",
    )
    job.stream_name = "test_stream"
    return job

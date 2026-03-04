# Python Standard Library
from unittest.mock import MagicMock

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.jobs.extract_ziphq_job import ExtractZiphqJob


@pytest.fixture
def job_params():
    return {
        "job_type": "ExtractZipJob",
        "depends_on": [],
        "source": {"type": "service", "service_name": "ziphq"},
        "destination": {"type": "service", "service_name": "baku_s3"},
        "params": {
            "input": {"endpoint": "approvals"},
            "output": {
                "format": "csv",
                "delimiter": ",",
                "quotechar": '"',
                "header": True,
                "encoding": "utf8",
                "compression": "gzip",
                "data_level": "level_3",
            },
        },
    }


@pytest.fixture
def extract_ziphq_job(job_params):
    job = ExtractZiphqJob(
        params=job_params,
        env_config=MagicMock(),
        secrets_handler=MagicMock(),
        metadata_handler=MagicMock(),
        pipeline_name="test_pipeline",
        pipeline_id="pipeline_id",
        pipeline_lock_key="lock_key",
        name="extract_zip",
        id="job_id",
        logger=MagicMock(),
        pipeline_base_directory=MagicMock(),
    )
    job.params = job_params
    job.env_config = MagicMock()
    job.secrets_handler = MagicMock()
    job.metadata_handler = MagicMock()
    job.pipeline_name = "test_pipeline"
    job.pipeline_id = "pipeline_id"
    job.pipeline_lock_key = "lock_key"
    job.name = "extract_zip"
    job.id = "job_id"
    job.logger = MagicMock()
    return job

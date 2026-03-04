"""Configuration and fixtures for ExtractZipJob integration tests."""

# Python Standard Library
import uuid

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.jobs.extract_ziphq_job import ExtractZiphqJob


@pytest.fixture
def mock_ziphq_api_responses():
    """Fixture providing mock Zip Hq API responses for testing."""
    return {
        "single_page_response": {
            "list": [
                {"id": 1, "name": "Test Approval 1", "status": "pending"},
                {"id": 2, "name": "Test Approval 2", "status": "approved"},
            ],
            "next_page_token": None,
        },
        "first_page_response": {
            "list": [
                {"id": 1, "name": "Test Approval 1", "status": "pending"},
                {"id": 2, "name": "Test Approval 2", "status": "approved"},
            ],
            "next_page_token": "token_123",
        },
        "second_page_response": {
            "list": [
                {"id": 3, "name": "Test Approval 3", "status": "denied"},
                {"id": 4, "name": "Test Approval 4", "status": "pending"},
            ],
            "next_page_token": None,
        },
    }


@pytest.fixture
def job_params():
    """Fixture providing job parameters for ExtractZiphqJob."""
    return {
        "job_type": "ExtractZiphqJob",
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
def extract_ziphq_job(job_params, config, logger):
    """Fixture providing a configured ExtractZiphqJob instance."""
    job = ExtractZiphqJob(
        params=job_params,
        env_config=config.env_config,
        secrets_handler=config.secrets_handler,
        metadata_handler=config.metadata_handler,
        pipeline_name="test_ziphq_pipeline",
        pipeline_id=str(uuid.uuid4()),
        pipeline_lock_key="extract_ziphq_approvals_lock",
        name="extract_ziphq_approvals",
        logger=logger,
        pipeline_base_directory="/tmp",
    )
    job._parse_input()
    return job

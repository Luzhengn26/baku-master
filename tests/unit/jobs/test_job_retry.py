# Python Standard Library
import uuid
from unittest import mock

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.jobs import JobInterface
from baku.utils import retry


class DummyJob(JobInterface):
    type = "dummy-job"

    def _parse_input(self):
        pass

    @retry()
    def _run(self):
        self.inner_logic()

    def inner_logic(self):
        pass


@pytest.mark.parametrize(
    "test_set",
    [
        {
            # Test case #0: (backwards compatibility) job fails without retries because retry params are not defined
            "expected_call_count": 1,
            "job_params": {},
            "side_effect": Exception,
        },
        {
            # Test case #1: job run once despite the retries parameters because no exceptions
            "expected_call_count": 1,
            "job_params": {
                "retries_params": {"retries": 100, "delay": 0.001},
            },
            "side_effect": None,
        },
        {
            # Test case #2: job does retries because retry params are defined
            "expected_call_count": 11,
            "job_params": {
                "retries_params": {"retries": 10, "delay": 0.001},
            },
            "side_effect": Exception,
        },
    ],
)
@pytest.mark.parametrize("pipeline_id", [str(uuid.uuid4())])
def test_retries(test_set, pipeline_id, metadata_handler, secrets_handler, env_config, logger):
    with mock.patch.object(DummyJob, "inner_logic", side_effect=test_set["side_effect"]) as mock_method:
        job = DummyJob(
            name="dummy-job",
            pipeline_id=pipeline_id,
            pipeline_name="dummy_pipeline",
            pipeline_lock_key="dummy_pipeline",
            params={"params": test_set["job_params"]},
            env_config=env_config,
            secrets_handler=secrets_handler,
            metadata_handler=metadata_handler,
            logger=logger,
            pipeline_base_directory=".",
            id=None,
        )
        job.run()
        assert mock_method.call_count == test_set["expected_call_count"]

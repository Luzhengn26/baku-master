# Python Standard Library
import uuid
from copy import copy
from unittest.mock import patch

# Baku Dependencies
from baku.pipeline import Pipeline

_job_params = {
    "test-run-sql": {
        "job_type": "RunSqlJob",
        "depends_on": [],
        "database": {
            "service_name": "redshift_dwh",
        },
        "dynamic_params": ["foo", "limit"],
        "params": {"sql_template_paths": ["pipelines/test-pipeline/templates/test-query.sql.jinja2"], "foo": "bar"},
    }
}


def test_dynamic_params(
    metadata_handler,
    secrets_handler,
    alert_handler,
    env_config,
    pipeline_config,
    logger,
    root_path,
    mocker,
):
    pipeline_config["jobs"] = _job_params
    pipeline_id = str(uuid.uuid4())
    pipeline = Pipeline(
        env_config=env_config,
        pipeline_config=pipeline_config,
        secrets_handler=secrets_handler,
        metadata_handler=metadata_handler,
        alert_handler=alert_handler,
        logger=logger,
        pipeline_base_directory=root_path,
        jobs_params={"test-run-sql": {"foo": "text", "limit": 10, "invalid": None}},
        id=pipeline_id,
    )

    pipeline._is_active = lambda: True
    pipeline._is_paused = lambda: False

    # Get wrapped logger from pipeline instance.
    logger = pipeline.logger

    with patch("baku.jobs.RunSqlJob", autospec=True) as MockJobClass:
        mock_job = MockJobClass.return_value

        pipeline.run()

        job_config = copy(pipeline_config["jobs"]["test-run-sql"])
        job_config["dynamic_params"] = {"foo": "text", "limit": 10}

        MockJobClass.assert_called_with(
            name="test-run-sql",
            pipeline_id=pipeline_id,
            pipeline_name="TestPipeline",
            pipeline_lock_key="TestPipeline",
            params=job_config,
            env_config=env_config,
            secrets_handler=secrets_handler,
            metadata_handler=metadata_handler,
            logger=logger,
            pipeline_base_directory=root_path,
        )

        mock_job.run.assert_called()

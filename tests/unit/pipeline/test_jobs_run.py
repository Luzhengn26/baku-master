# Python Standard Library
import uuid
from copy import copy
from datetime import datetime
from unittest.mock import ANY, call, patch

# Third Party Dependencies
from freezegun import freeze_time

# Baku Dependencies
from baku import state
from baku.pipeline import Pipeline

_job_params = {
    "test-run-sql": {
        "job_type": "RunSqlJob",
        "depends_on": [],
        "database": {
            "service_name": "redshift_dwh",
        },
        "params": {"sql_template_paths": ["pipelines/test-pipeline/templates/test-query.sql.jinja2"]},
    }
}


def test_jobs_run(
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
        id=pipeline_id,
    )

    pipeline._is_active = lambda: True
    pipeline._is_paused = lambda: False

    # Get wrapped logger from pipeline instance.
    logger = pipeline.logger

    with patch("baku.jobs.RunSqlJob", autospec=True) as MockJobClass:
        mock_job = MockJobClass.return_value

        pipeline.run()

        expected_params = copy(pipeline_config["jobs"]["test-run-sql"])
        MockJobClass.assert_called_with(
            name="test-run-sql",
            pipeline_id=pipeline_id,
            pipeline_name="TestPipeline",
            pipeline_lock_key="TestPipeline",
            params=expected_params,
            env_config=env_config,
            secrets_handler=secrets_handler,
            metadata_handler=metadata_handler,
            logger=logger,
            pipeline_base_directory=root_path,
        )

        mock_job.run.assert_called()


def test_jobs_run_fail(
    metadata_handler,
    secrets_handler,
    alert_handler,
    env_config,
    pipeline_config,
    logger,
    root_path,
    mocker,
):
    """
    Test that a job failure is handled correctly by the pipeline.
    Also test pipeline doesn't dramatically crash when owner is None.
    """
    pipeline_config["jobs"] = _job_params
    pipeline_config["owner"] = None
    pipeline_id = str(uuid.uuid4())
    pipeline = Pipeline(
        env_config=env_config,
        pipeline_config=pipeline_config,
        secrets_handler=secrets_handler,
        metadata_handler=metadata_handler,
        alert_handler=alert_handler,
        logger=logger,
        pipeline_base_directory=root_path,
        id=pipeline_id,
    )

    pipeline._is_active = lambda: True
    pipeline._is_paused = lambda: False

    # Get wrapped logger from pipeline instance.
    logger = pipeline.logger
    logger.error = mocker.Mock()
    logger.critical = mocker.Mock()

    with patch("baku.jobs.RunSqlJob", autospec=True) as MockJobClass:
        mock_job = MockJobClass.return_value
        mock_job.run.return_value = {"state": state.FAILED, "exception": "Mocked job failure"}

        result = pipeline.run()

        logger.error.assert_called_with("Job test-run-sql failed: Mocked job failure")
        logger.critical.assert_called_with(f"Pipeline TestPipeline, id {pipeline_id} failed on step test-run-sql")
        assert result["state"] == state.FAILED
        assert result["exception"] == "Mocked job failure"


@freeze_time("2020-10-01 02:00:00")
def test_pipeline_state_update(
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
        id=pipeline_id,
    )

    pipeline._is_active = lambda: True
    pipeline._is_paused = lambda: False

    # Get wrapped logger from pipeline
    logger = pipeline.logger
    logger.error = mocker.Mock()
    logger.critical = mocker.Mock()

    with patch("baku.jobs.RunSqlJob", autospec=True) as MockJobClass:
        mock_job = MockJobClass.return_value
        mock_job.run.return_value = {"state": state.FAILED, "exception": "Exception"}

        result = pipeline.run()

        logger.error.assert_called_with("Job test-run-sql failed: Exception")
        logger.critical.assert_called_with(f"Pipeline TestPipeline, id {pipeline_id} failed on step test-run-sql")

        metadata_handler.execute.assert_has_calls(
            [
                call(
                    "\n        INSERT INTO baku_metadata.pipeline_event_log (\n            id,\n            created,\n            pipeline_id,\n            pipeline_name,\n            pipeline_state)\n        VALUES (%s, %s, %s, %s, %s);\n        ",  # noqa: B950
                    (ANY, datetime.utcnow(), pipeline.id, pipeline.name, state.NOT_STARTED.code),
                ),
                call(
                    """
        SET lock_timeout TO '1';
        DELETE FROM baku_metadata.pipeline_locks
        WHERE pipeline_name = %(pipeline_name)s
            AND lock_key = %(lock_key)s
            AND expires_at < clock_timestamp();

        INSERT INTO baku_metadata.pipeline_locks
            (
                lock_key,
                pipeline_name,
                pipeline_id,
                expires_at
            )
        VALUES
            (
                %(lock_key)s,
                %(pipeline_name)s,
                %(pipeline_id)s,
                clock_timestamp() + interval '60 minutes'
            );
        SET lock_timeout TO 0;
        """,
                    {
                        "lock_key": "TestPipeline",
                        "pipeline_name": pipeline.name,
                        "pipeline_id": pipeline.id,
                    },
                ),
                call(
                    "\n        INSERT INTO baku_metadata.pipeline_event_log (\n            id,\n            created,\n            pipeline_id,\n            pipeline_name,\n            pipeline_state)\n        VALUES (%s, %s, %s, %s, %s);\n        ",  # noqa: B950
                    (ANY, datetime.utcnow(), pipeline.id, pipeline.name, state.IN_PROGRESS.code),
                ),
                call(
                    "\n        INSERT INTO baku_metadata.pipeline_event_log (\n            id,\n            created,\n            pipeline_id,\n            pipeline_name,\n            pipeline_state)\n        VALUES (%s, %s, %s, %s, %s);\n        ",  # noqa: B950
                    (ANY, datetime.utcnow(), pipeline.id, pipeline.name, state.FAILED.code),
                ),
                call(
                    """SET lock_timeout TO '1';
        DELETE FROM baku_metadata.pipeline_locks WHERE pipeline_id = %s;
        SET lock_timeout TO 0;
        """,
                    (pipeline_id,),
                ),
            ]
        )

        assert result == {
            "id": pipeline.id,
            "name": pipeline.name,
            "state": state.FAILED,
            "exception": "Exception",
        }


@freeze_time("2020-10-01 02:00:00")
def test_pipeline_skipped_permutations(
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
        id=pipeline_id,
    )
    # Get wrapped logger from pipeline
    logger = pipeline.logger
    logger.info = mocker.Mock()

    # active and paused
    pipeline._is_active = lambda: True
    pipeline._is_paused = lambda: True
    result = pipeline.run()
    assert result["state"] == state.SKIPPED_INACTIVE
    assert call(f"Pipeline {pipeline.name} skipped. is_active: {True}, is_paused: {True}") in logger.info.mock_calls

    #  active and not paused
    pipeline._is_active = lambda: True
    pipeline._is_paused = lambda: False
    with patch("baku.jobs.RunSqlJob", autospec=True) as MockJobClass:
        mock_job = MockJobClass.return_value
        mock_job.run.return_value = {"state": state.SUCCESS, "result": "success"}
        result = pipeline.run()
        assert result["state"] == state.SUCCESS

    # not active and not paused
    pipeline._is_active = lambda: False
    pipeline._is_paused = lambda: False
    result = pipeline.run()
    assert result["state"] == state.SKIPPED_INACTIVE
    assert call(f"Pipeline {pipeline.name} skipped. is_active: {False}, is_paused: {False}") in logger.info.mock_calls

    # not active and paused
    pipeline._is_active = lambda: False
    pipeline._is_paused = lambda: True
    result = pipeline.run()
    assert result["state"] == state.SKIPPED_INACTIVE
    assert call(f"Pipeline {pipeline.name} skipped. is_active: {False}, is_paused: {True}") in logger.info.mock_calls

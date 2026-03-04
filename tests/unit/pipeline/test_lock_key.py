# Python Standard Library
import uuid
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
        "table_name": "my-table",
        "table_schema": "public",
    }
}


@freeze_time("2020-10-01 02:00:01")
def test_lock_key(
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
    pipeline_config["lock_key_params"] = [
        "jobs.test-run-sql.table_schema",
        "jobs.test-run-sql.table_name",
    ]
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
        mock_job.run.return_value = {"state": state.FAILED, "exception": "Exception"}

        pipeline.run()

        expected_lock_key = "TestPipeline_public_my-table"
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
                        "lock_key": expected_lock_key,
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

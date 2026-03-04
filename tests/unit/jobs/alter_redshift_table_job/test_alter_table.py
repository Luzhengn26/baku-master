# Python Standard Library
import uuid
from unittest.mock import call

# Baku Dependencies
from baku import state
from baku.jobs import AlterRedshiftTableJob

_dynamic_params = {
    "table_schema": "public",
    "table_name": "test_table",
    "new_distribution_style": "KEY",
    "new_distribution_column": "table_id_column",
    "new_sort_columns": ["table_timestamp"],
}


def test_alter_distribution_and_sorting(
    metadata_handler, secrets_handler, env_config, logger, job_params, redshift_dwh, mocker
):
    job_params["dynamic_params"] = _dynamic_params
    job = AlterRedshiftTableJob(
        name="alter_table_test",
        pipeline_id=str(uuid.uuid4()),
        pipeline_name="alter_table_test",
        pipeline_lock_key="alter_table_test",
        params=job_params,
        env_config=env_config,
        secrets_handler=secrets_handler,
        metadata_handler=metadata_handler,
        logger=logger,
        pipeline_base_directory="",
        id=None,
    )

    job._get_redshift_handler = lambda *args: redshift_dwh
    job._update_job_state = mocker.Mock()
    job._validate_table_presence = lambda *args: True
    job._validate_columns_presence = lambda *args: True
    job._validate_distribution_change = lambda *args: True
    job._validate_sorting_change = lambda *args: True

    job.run()

    redshift_dwh.execute.assert_has_calls(
        [
            call("ALTER TABLE public.test_table ALTER DISTSTYLE KEY DISTKEY table_id_column;"),
            call("ALTER TABLE public.test_table ALTER SORTKEY (table_timestamp);"),
        ]
    )

    job._update_job_state.assert_called_with(state.SUCCESS)

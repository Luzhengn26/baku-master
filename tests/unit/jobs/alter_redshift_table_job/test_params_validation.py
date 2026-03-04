# Python Standard Library
import uuid
from unittest.mock import ANY, call

# Baku Dependencies
from baku import exceptions, state
from baku.jobs import AlterRedshiftTableJob

_dynamic_params = {
    "table_schema": "public",
    "table_name": "test_table",
    "new_distribution_style": "KEY",
    "new_distribution_column": "table_id_column",
    "new_sort_columns": ["table_timestamp"],
}


def test_table_presence_validation(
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
    job._update_event_info = mocker.Mock()
    job._update_job_state = mocker.Mock()

    redshift_dwh.execute.return_value = iter([])

    job.run()

    redshift_dwh.execute.assert_has_calls(
        [
            call(
                "SELECT n.nspname || '.' || c.relname FROM pg_namespace AS n INNER JOIN pg_class AS c ON n.oid = c.relnamespace WHERE n.nspname = %s AND c.relname = %s;",  # noqa: B950
                vars=("public", "test_table"),
            )
        ]
    )

    job._update_job_state.assert_called_with(state.FAILED)
    job._update_event_info.assert_called_with(
        exception_class=str(exceptions.UndefinedTableError),
        exception_object=ANY,
        exception_message="public.test_table does not exist.",
        exception_traceback=ANY,
    )


def test_columns_presence_validation(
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
    job._update_event_info = mocker.Mock()
    job._update_job_state = mocker.Mock()
    job._validate_table_presence = lambda *args: True

    redshift_dwh.execute.return_value = [[(None,)]]

    job.run()

    redshift_dwh.execute.assert_has_calls(
        [
            call(
                "SELECT a.attname FROM pg_namespace AS n INNER JOIN pg_class AS c ON n.oid = c.relnamespace INNER JOIN pg_attribute AS a ON c.oid = a.attrelid LEFT OUTER JOIN pg_attrdef AS adef ON a.attrelid = adef.adrelid AND a.attnum = adef.adnum WHERE c.relkind = 'r' AND a.attnum > 0 AND n.nspname = %s AND c.relname = %s;",  # noqa: B950
                vars=("public", "test_table"),
            )
        ]
    )

    job._update_job_state.assert_called_with(state.FAILED)
    job._update_event_info.assert_called_with(
        exception_class=str(exceptions.InvalidArgumentError),
        exception_object=ANY,
        exception_message="public.test_table does not contain columns table_id_column, table_timestamp",
        exception_traceback=ANY,
    )


def test_distribution_change_validation(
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
    job._update_event_info = mocker.Mock()
    job._update_job_state = mocker.Mock()
    job._validate_table_presence = lambda *args: True
    job._validate_columns_presence = lambda *args: True

    redshift_dwh.execute.return_value = iter([[("KEY(table_id_column)",)]])

    job.run()

    redshift_dwh.execute.assert_called_with(
        "SELECT CASE WHEN c.reldiststyle = 0 THEN 'EVEN' WHEN c.reldiststyle = 1 THEN 'KEY' WHEN c.reldiststyle = 8 THEN 'ALL' WHEN c.reldiststyle = 9 THEN 'AUTO' ELSE 'UNKNOWN DISTSTYLE' END FROM pg_namespace AS n INNER JOIN pg_class AS c ON n.oid = c.relnamespace WHERE n.nspname = %s AND c.relname = %s;",  # noqa: B950
        vars=("public", "test_table"),
    )

    job._update_job_state.assert_called_with(state.FAILED)
    job._update_event_info.assert_called_with(
        exception_class=str(exceptions.InvalidArgumentError),
        exception_object=ANY,
        exception_message="public.test_table is already distributed by KEY(table_id_column)",
        exception_traceback=ANY,
    )


def test_sorting_change_validation(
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
    job._update_event_info = mocker.Mock()
    job._update_job_state = mocker.Mock()
    job._validate_table_presence = lambda *args: True
    job._validate_columns_presence = lambda *args: True
    job._validate_distribution_change = lambda *args: True

    redshift_dwh.execute.return_value = iter([[("table_timestamp", 1)]])

    job.run()

    redshift_dwh.execute.assert_called_with(
        "SELECT a.attname, a.attsortkeyord as sort_position FROM pg_namespace AS n INNER JOIN pg_class AS c ON n.oid = c.relnamespace INNER JOIN pg_attribute AS a ON c.oid = a.attrelid WHERE c.relkind = 'r' AND abs(a.attsortkeyord) > 0 AND a.attnum > 0 AND n.nspname = %s AND c.relname = %s ORDER BY a.attname;",  # noqa: B950
        vars=("public", "test_table"),
    )

    job._update_job_state.assert_called_with(state.FAILED)
    job._update_event_info.assert_called_with(
        exception_class=str(exceptions.InvalidArgumentError),
        exception_object=ANY,
        exception_message="public.test_table is already sorted by 'table_timestamp'",
        exception_traceback=ANY,
    )

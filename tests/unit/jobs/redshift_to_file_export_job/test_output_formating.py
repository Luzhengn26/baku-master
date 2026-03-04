# Python Standard Library
import uuid
from unittest.mock import patch

# Third Party Dependencies
from freezegun import freeze_time

# Baku Dependencies
from baku.jobs import RedshiftToFileExportJob


@freeze_time("2020-10-01 02:00:00")
def test_write_to_file_system(
    root_path,
    metadata_handler,
    secrets_handler,
    storage_handler,
    gpg_handler,
    db_handler,
    catalog_handler,
    sftp_handler,
    env_config,
    logger,
    job_params,
    mocker,
):
    job_params["params"]["query"] = {
        "template": root_path + "/tests/unit/jobs/redshift_to_file_export_job/test_render_query.sql.jinja2",
        "variables": {"limit": 10},
    }
    job_params["upload_path"] = ("data/dwh_exports/dwh_data_%Y_%m_%d.csv",)
    job_params["format"] = {"type": "CSV", "delimiter": ",", "quotechar": '"'}

    job = RedshiftToFileExportJob(
        name="redshift_to_file_export_test",
        pipeline_id=str(uuid.uuid4()),
        pipeline_name="redshift_to_file_export_pipeline_test",
        pipeline_lock_key="redshift_to_file_export_pipeline_test",
        params=job_params,
        env_config=env_config,
        secrets_handler=secrets_handler,
        metadata_handler=metadata_handler,
        logger=logger,
        pipeline_base_directory="",
        id=None,
    )

    job._get_source_handler = lambda *args: db_handler
    job._get_destination_handler = lambda *args: sftp_handler
    job._get_catalog_handler = lambda *args: catalog_handler
    job._update_event_info = mocker.Mock()
    job._write_query_to_destination = mocker.Mock()
    job._write_query_to_destination.return_value = 10  # Fake number for row_count

    # Mock query results just to test the call with correct parameters.
    results_chunk = iter([[{"column": "fake-results-value"}]])
    db_handler.execute.return_value = results_chunk

    with patch(
        "baku.jobs.redshift_to_file_export_job.peek_iter",
        return_value=([{"column": "fake-results-value"}], results_chunk),
    ) as patched_peek_iter:
        job.run()

        patched_peek_iter.assert_called_with(results_chunk)

        job._write_query_to_destination.assert_called_with(
            destination_handler=sftp_handler,
            chunk_iterator=results_chunk,
            destination_path="data/dwh_exports/dwh_data_2020_10_01.csv",
            gpg_recipient=None,
            type="CSV",
            delimiter=",",
            quotechar='"',
        )

        job._update_event_info.assert_called_with(num_rows_writen=10)

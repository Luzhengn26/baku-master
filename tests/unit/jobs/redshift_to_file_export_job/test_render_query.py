# Python Standard Library
import uuid

# Third Party Dependencies
import psycopg2

# Baku Dependencies
from baku.jobs import RedshiftToFileExportJob


def test_render_query(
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
):
    job_params["params"]["query"] = {
        "template": root_path + "/tests/unit/jobs/redshift_to_file_export_job/test_render_query.sql.jinja2",
        "variables": {"limit": 10},
    }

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

    # Mock query results just to test the call with correct parameters.
    results_chunk = [{"column": "fake-results-value"}]
    db_handler.execute.return_value = [results_chunk]

    job.run()

    db_handler.execute.assert_called_with("select 1 limit 10;", cursor_factory=psycopg2.extras.RealDictCursor)

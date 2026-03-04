# Python Standard Library
import pathlib

# Third Party Dependencies
import psycopg2
import psycopg2.extras
import pytest

# Baku Dependencies
from baku.jobs import extract_postgresql_table
from baku.pipeline import load_pipeline


@pytest.fixture
def postgres_extract_job(
    config, logger, reset_baku_db, reset_source_db, load_fixtures_on_source_db, write_source_db_data
) -> extract_postgresql_table.ExtractPostgreSQLAuditLogJob:
    """Prepares postgres job instance"""
    current_path = pathlib.Path(__file__).parent
    # Create a fake pipeline for use in manually initialising a job to test it's methods
    pipeline = load_pipeline(
        pipeline_path=f"{current_path.parent}/pipeline_audit_log_import.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    job_name = "extract-postgresql-test-table"
    job_instance = extract_postgresql_table.ExtractPostgreSQLAuditLogJob(
        name=job_name,
        pipeline_id=pipeline.id,
        pipeline_name=pipeline.name,
        pipeline_lock_key=pipeline.lock_key,
        params=pipeline.pipeline_config["jobs"][job_name],
        env_config=pipeline.env_config,
        secrets_handler=pipeline.secrets_handler,
        metadata_handler=pipeline.metadata_handler,
        logger=logger,
        pipeline_base_directory=current_path,
    )
    job_instance._parse_input()
    job_instance.source_connection = job_instance._get_source_handler().connect()
    job_instance.source_cursor = job_instance.source_connection.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    return job_instance

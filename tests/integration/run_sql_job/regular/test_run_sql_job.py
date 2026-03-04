# Python Standard Library
import logging
import pathlib

# Baku Dependencies
from baku.pipeline import load_pipeline
from baku.state import SUCCESS


def test_run_sql_job(config, logger):
    """Test that a pipeline with a single RunSQLJob"""
    current_path = pathlib.Path(__file__).parent
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/run-sql-test.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    run_sql_job = pipeline.jobs["run-simple-redshift-query"]
    pipeline_result = pipeline.run()

    assert run_sql_job.db_handler.labels == {
        "app": "baku",
        "pipeline_name": pipeline.name,
        "pipeline_id": pipeline.id,
        "job_name": run_sql_job.name,
        "job_id": run_sql_job.id,
        "team": "dwh",
    }

    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"


def test_run_athena_sql_job_executes_query(config, logger, caplog):
    """Test that RunSQLJob with Athena handler calls execute() method to run the query"""
    current_path = pathlib.Path(__file__).parent
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/run-sql-athena-test.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )

    with caplog.at_level(logging.DEBUG):
        pipeline.run()

    assert "AthenaHandler execute method called" in caplog.text

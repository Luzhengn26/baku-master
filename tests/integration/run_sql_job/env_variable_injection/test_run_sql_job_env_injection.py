# Python Standard Library
import itertools
import os
import pathlib

# Baku Dependencies
import baku.handlers.db
from baku import state as baku_state
from baku.pipeline import load_pipeline


def fetch_db_data(q: str, db: baku.handlers.db.RDBHandlerInterface):
    return list(itertools.chain.from_iterable(db.execute(q)))


def test_run_sql_job_env_injection(config, logger, reset_baku_db):
    """Test that a pipeline with a single RunSQLJob"""
    current_path = pathlib.Path(__file__).parent
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/run-sql-with-env-var.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == baku_state.SUCCESS, f"Unexpected pipeline result: {pipeline_result}"


def test_run_sql_job_error_sanitization(config, logger, reset_baku_db, baku_db):
    """Test runs a pipeline with a job referencing a template with invalid SQL and secret usage
    It validates that secrets are not written to the job_event_log table via exceptions when a job fails
    """
    current_path = pathlib.Path(__file__).parent
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/run-sql-with-env-var.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    # use the same pipeline with a different template and template variables
    env_name = "N26_ENV"

    pipeline.pipeline_config["jobs"]["run-query"]["params"]["sql_template_paths"] = ["error_query.sql.jinja2"]
    pipeline.pipeline_config["jobs"]["run-query"]["params"]["template_variables"]["n26_env"] = env_name
    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == baku_state.FAILED, f"Unexpected pipeline result: {pipeline_result}"

    # fetch job exception messages
    query = """SELECT event_info
               FROM baku_metadata.job_event_log
               WHERE job_name = 'run-query'
               AND job_state = 300"""
    result = fetch_db_data(query, baku_db)
    assert len(result) == 1, "Other test run data must not be included in assertion testing"

    # this is the data that must not appear in the logs
    sensitive_env_var_data = os.getenv(env_name)

    assert sensitive_env_var_data not in result[0][0]["exception_class"]
    assert sensitive_env_var_data not in result[0][0]["exception_object"]
    assert sensitive_env_var_data not in result[0][0]["exception_message"]
    assert sensitive_env_var_data not in result[0][0]["exception_traceback"]

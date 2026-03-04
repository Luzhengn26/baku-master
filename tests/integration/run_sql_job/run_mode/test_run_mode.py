# Python Standard Library
import pathlib

# Baku Dependencies
from baku.pipeline import load_pipeline
from baku.state import FAILED, SUCCESS


def test_consecutive_pipeline_runs_with_run_mode_once(config, logger, baku_db, redshift_dwh):
    reset_query = "DROP TABLE IF EXISTS public.run_sql_job_test CASCADE "
    redshift_dwh.execute(reset_query)

    current_path = pathlib.Path(__file__).parent
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/test-ddl-pipeline-run-mode-once.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )

    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"

    # If the pipeline job were to run for the second time, it would fail on DDL error ~ table already exists
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/test-ddl-pipeline-run-mode-once.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline_result = pipeline.run()
    # Since it's not about to run for the second time, it exits without running the DDL, therefore succeeding
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"


def test_consecutive_pipeline_runs_with_run_mode_on_change(config, logger, redshift_dwh):
    reset_query = "DROP TABLE IF EXISTS public.run_sql_job_test CASCADE "
    redshift_dwh.execute(reset_query)

    current_path = pathlib.Path(__file__).parent
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/test-ddl-pipeline-run-mode-on-change.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )

    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"

    # If the pipeline job were to run for the second time, it would fail on DDL error ~ table already exists
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/test-ddl-pipeline-run-mode-on-change.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline_result = pipeline.run()
    # Since it's not about to run for the second time, it exits without running the DDL, therefore succeeding
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"

    # Drop the table, add a view template (which invalidates the hash) and re-run
    # This should run, create the table and new view without error
    redshift_dwh.execute(reset_query)
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/test-ddl-pipeline-run-mode-on-change.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline.pipeline_config["jobs"]["create-table"]["params"]["sql_template_paths"] = [
        "create-table.sql.jinja2",
        "create-view.sql.jinja2",
    ]
    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"


def test_consecutive_pipeline_runs_with_run_mode_always(config, logger, redshift_dwh):
    reset_query = "DROP TABLE IF EXISTS public.run_sql_job_test CASCADE "
    redshift_dwh.execute(reset_query)

    current_path = pathlib.Path(__file__).parent
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/test-ddl-pipeline-run-mode-always.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )

    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"

    # Since the job is set to always run, it's going to simply go forward with running the job
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/test-ddl-pipeline-run-mode-always.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline_result = pipeline.run()
    # Since the table already exists, we expect the pipeline to fail
    assert pipeline_result["state"] == FAILED, f"Unexpected pipeline result: {pipeline_result}"


def test_consecutive_pipeline_runs_with_run_mode_exception(config, logger, redshift_dwh):
    reset_query = "DROP TABLE IF EXISTS public.run_sql_job_test CASCADE "
    redshift_dwh.execute(reset_query)

    current_path = pathlib.Path(__file__).parent
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/test-ddl-pipeline-run-mode-exception.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )

    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == FAILED, f"Unexpected pipeline result: {pipeline_result}"

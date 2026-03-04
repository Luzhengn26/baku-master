# Python Standard Library
import pathlib

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.pipeline import load_pipeline
from baku.state import FAILED, SUCCESS, WARNING


@pytest.mark.parametrize(
    "pipeline_name, result",
    [
        ("continue-on-job-failure.yaml", SUCCESS),
        ("warning-on-job-failure.yaml", WARNING),
        ("fail-on-job-failure.yaml", FAILED),
        ("default-on-job-failure.yaml", FAILED),
    ],
)
def test_run_sql_job(config, logger, baku_db, create_partial_success_env, pipeline_name, result):
    """Test that a pipeline with a single RunSQLJob."""
    current_path = pathlib.Path(__file__).parent

    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/{pipeline_name}",
        config=config,
        logger=logger,
    )
    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == result, f"Unexpected pipeline result: {pipeline_result}"

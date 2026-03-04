# Python Standard Library
import pathlib

# Baku Dependencies
from baku.pipeline import load_pipeline
from baku.state import SUCCESS


def test_dir_template_job(config, logger, baku_db):
    """Test that a pipeline with a single RunSQLJob."""
    current_path = pathlib.Path(__file__).parent

    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/run-dir-template.yaml",
        config=config,
        logger=logger,
    )
    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"

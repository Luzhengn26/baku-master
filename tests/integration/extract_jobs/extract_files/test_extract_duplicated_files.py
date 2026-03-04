"""Test file extraction and transformation."""

# Python Standard Library
import pathlib

# Baku Dependencies
from baku.pipeline import load_pipeline
from baku.state import SUCCESS


def test_extract_duplicated_file(
    config, logger, baku_db, reset_baku_db, baku_s3, baku_catalog, setup_and_reset_localstack
):
    secrets_handler = config.secrets_handler
    source_handler = secrets_handler.get_service("baku_s3_other", config.env_config)
    destination_handler = secrets_handler.get_service("baku_s3_another", config.env_config)

    with setup_and_reset_localstack(handler=source_handler):
        """Test the ExtractFileJob successfully downloads a file and catalogs it."""
        current_path = pathlib.Path(__file__).parent

        pipeline = load_pipeline(
            pipeline_path=f"{current_path}/test-file-extract.yaml",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )
        pipeline_result = pipeline.run()
        assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"

        catalog_output = baku_catalog.get_s3_files_to_process(
            source_pipeline_name=pipeline.name, source_job_name=["extract-file"], max_files_per_batch=1000
        )

        assert len(catalog_output) == 2, f"expected 2 file written to s3_catalog, got {len(catalog_output)}"

        # Remove extracted files from localstack
        [destination_handler.delete(i[2]) for i in catalog_output]

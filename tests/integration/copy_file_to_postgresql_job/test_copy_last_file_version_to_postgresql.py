"""Test uploading only last version of file"""

# Python Standard Library
import pathlib

# Baku Dependencies
from baku.pipeline import load_pipeline
from baku.state import FAILED, SUCCESS


def test_run_extract_updated_file_pipeline(config, logger, baku_db, reset_baku_db, baku_s3, baku_catalog) -> None:
    """Test the Pipeline skip corrupted files while uploading to dest DB
    Case scenario:
        pipeline run #1 - Fail on transform-extracted-files due to columns type mismatch
                        (expected BIGINT, but got VARCHAR)
        pipeline run #2 - Successfully uploads a new version of file with correct types
    """
    base_path = pathlib.Path(__file__).parent
    pipeline_path = base_path / "test-last-version-file-copy-to-pg.yaml"
    local_files_path = base_path / "local_files"
    file_with_invalid_content = "test_file_123456_invalid.csv"
    file_with_valid_content = "test_file_123456.csv"
    destination_file_path = f"s3://n26-etl-local/other/{file_with_valid_content}"

    # ======= PART I - first attempt to upload a file - should fail on "transform-extracted-files"
    #                  because of missing "raw_data" in the generated file
    logger.info("========= PART I =========")
    with open(local_files_path / file_with_invalid_content) as f_in:
        with baku_s3.open(destination_file_path, mode="w") as f_out:
            f_out.write(f_in.read())

    pipeline_1st_attempt_result = load_pipeline(
        pipeline_path=pipeline_path,
        pipeline_parameters={},
        config=config,
        logger=logger,
    ).run()

    assert pipeline_1st_attempt_result["state"] == FAILED, f"Unexpected pipeline result: {pipeline_1st_attempt_result}"

    # ======= PART II  - run pipeline again to verify that file uploading will be skipped for same file
    logger.info("========= PART II =========")
    with open(local_files_path / file_with_valid_content) as f_in:
        with baku_s3.open(destination_file_path, mode="w") as f_out:
            f_out.write(f_in.read())

    pipeline_2nd_attempt_result = load_pipeline(
        pipeline_path=pipeline_path,
        pipeline_parameters={},
        config=config,
        logger=logger,
    ).run()

    assert pipeline_2nd_attempt_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_2nd_attempt_result}"

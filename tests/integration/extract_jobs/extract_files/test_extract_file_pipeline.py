"""Test file extraction and transformation."""

# Python Standard Library
import gzip
import pathlib

# Baku Dependencies
from baku.pipeline import load_pipeline
from baku.state import SUCCESS


def test_run_extract_file_pipeline(config, logger, baku_db, reset_baku_db, baku_s3, baku_catalog):
    """Test the ExtractFileJob successfully downloads a file and catalogs it. Test also validates file contents."""
    current_path = pathlib.Path(__file__).parent
    fixture_path = "s3://n26-etl-local/other/ABC_123456.csv.gz"

    with gzip.open(f"{current_path}/ABC_123456.csv.gz", mode="r") as f:
        file_to_upload = f.read().decode("utf-8")
        with baku_s3.open(fixture_path, mode="w") as f_out:
            f_out.write(file_to_upload)

    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/test-file-extract.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline_result = pipeline.run()

    # get extracted content and match against source
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"
    catalog_output = baku_catalog.get_s3_files_to_process(
        source_pipeline_name=pipeline.name, source_job_name=["extract-file"], max_files_per_batch=1000
    )
    assert len(catalog_output) == 1, f"expected 1 file written to s3_catalog, got {len(catalog_output)}"
    with baku_s3.open(catalog_output[0][2], mode="r", encoding="utf-8") as f:
        downloaded_file = f.read()
        assert (
            file_to_upload.replace("\r\n", "\n") == downloaded_file
        ), f"Contents of downloaded file do not match. Expected: {file_to_upload}, Got: {downloaded_file}"

    # get the source filename from transformed files and match against extracted file
    catalog_output = baku_catalog.get_s3_files_to_process(
        source_pipeline_name=pipeline.name, source_job_name=["transform-extracted-files"], max_files_per_batch=1000
    )
    assert len(catalog_output) == 1, f"expected 1 file written to s3_catalog, got {len(catalog_output)}"
    with baku_s3.open(catalog_output[0][2], mode="r", encoding="utf-8") as f:
        file_name = f.read().split("\n")[0].split(",")[-2]
        assert file_name == "ABC_123456.csv.gz", f"Filename didn't match. Expected: ABC_123456.csv.gz, Got: {file_name}"

    # Clean localstack
    baku_s3.delete(fixture_path)


def test_run_extract_updated_file_pipeline(config, logger, baku_db, reset_baku_db, baku_s3, baku_catalog):
    """Test the ExtractFileJob successfully downloads an updated file and catalogs it.
    Case scenario:
        pipeline run #1 - Upload initial file
        pipeline run #2 - Skip uploading file since content hasn't been changed
        pipeline run #3 - Modify original file and upload it again
        pipeline run #4 - Skip uploading file of modified file since content hasn't been changed
        pipeline run #5 - Modify file again (rollback to original state) and upload it again
    """
    current_path = pathlib.Path(__file__).parent
    pipeline_path = current_path / "test-file-extract.yaml"
    file_path_v1 = current_path / "ABC_123456.csv.gz"
    file_path_v2 = current_path / "ABC_123456_v2.csv.gz"
    fixture_path = "s3://n26-etl-local/other/ABC_123456.csv.gz"

    def get_all_files_in_s3_catalog(pipeline_name_to_check: str, job_name: str) -> int:
        return baku_catalog.run_query(
            query="""
            SELECT
                count(1) AS num
            FROM baku_catalog.s3_catalog
            WHERE pipeline_name = %(pipeline_name)s
            AND job_name = %(job_name)s
            """,
            query_variables={"pipeline_name": pipeline_name_to_check, "job_name": job_name},
            first_result_only=True,
        )[0]

    def assert_results(
        pipeline_run_result: dict,
        expected_s3_catalog_files_amount: int,
        expected_s3_files_ready_to_import: int,
    ):
        assert pipeline_run_result["state"] == SUCCESS, AssertionError(
            f"Unexpected pipeline result: {pipeline_run_result}"
        )
        for job in ["extract-file", "transform-extracted-files"]:
            s3_catalog_files_amount = get_all_files_in_s3_catalog(pipeline_run_result["name"], job)
            assert s3_catalog_files_amount == expected_s3_catalog_files_amount, AssertionError(
                f"expected {expected_s3_catalog_files_amount} file written to s3_catalog, "
                f"got {s3_catalog_files_amount} and job={job}"
            )

        s3_files_ready_to_import = len(
            baku_catalog.get_s3_files_to_process(
                source_pipeline_name=pipeline_run_result["name"],
                source_job_name=["transform-extracted-files"],
                max_files_per_batch=1000,
            )
        )

        assert s3_files_ready_to_import == expected_s3_files_ready_to_import, AssertionError(
            f"expected {expected_s3_files_ready_to_import} file in s3_catalog ready to import,"
            f" got {s3_files_ready_to_import}"
        )

    # ======== PART I   - upload an initial file to the "other" S3 bucket and run pipeline
    logger.info("========= PART I   =========")
    with gzip.open(file_path_v1, mode="r") as f:
        file_to_upload = f.read().decode("utf-8")
        with baku_s3.open(fixture_path, mode="w") as f_out:
            f_out.write(file_to_upload)

    pipeline_1st_run = load_pipeline(
        pipeline_path=pipeline_path,
        pipeline_parameters={},
        config=config,
        logger=logger,
    )

    pipeline_1st_run_result = pipeline_1st_run.run()
    assert_results(
        pipeline_run_result=pipeline_1st_run_result,
        expected_s3_catalog_files_amount=1,
        expected_s3_files_ready_to_import=1,
    )

    # ======== PART II  - run pipeline again to verify that file uploading will be skipped for same file
    logger.info("========= PART II  =========")
    pipeline_2rd_run = load_pipeline(
        pipeline_path=pipeline_path,
        pipeline_parameters={},
        config=config,
        logger=logger,
    )

    pipeline_2rd_run_result = pipeline_2rd_run.run()
    assert_results(
        pipeline_run_result=pipeline_2rd_run_result,
        expected_s3_catalog_files_amount=1,
        expected_s3_files_ready_to_import=1,
    )

    # ======== PART III - upload modified file to the same path on the "other" S3 bucket and verify if uploading succeed
    logger.info("========= PART III =========")
    # re-write existing file with new one on the source S3 bucket
    with gzip.open(file_path_v2, mode="r") as f:
        file_to_upload = f.read().decode("utf-8")
        with baku_s3.open(fixture_path, mode="w") as f_out:
            f_out.write(file_to_upload)

    pipeline_3rd_run = load_pipeline(
        pipeline_path=pipeline_path,
        pipeline_parameters={},
        config=config,
        logger=logger,
    )

    pipeline_3rd_run_result = pipeline_3rd_run.run()
    assert_results(
        pipeline_run_result=pipeline_3rd_run_result,
        expected_s3_catalog_files_amount=2,
        expected_s3_files_ready_to_import=1,
    )

    # ======== PART IV - repeat skip step with new file
    logger.info("========= PART IV  =========")
    pipeline_4rd_run = load_pipeline(
        pipeline_path=pipeline_path,
        pipeline_parameters={},
        config=config,
        logger=logger,
    )

    pipeline_4rd_run_result = pipeline_4rd_run.run()
    assert_results(
        pipeline_run_result=pipeline_4rd_run_result,
        expected_s3_catalog_files_amount=2,
        expected_s3_files_ready_to_import=1,
    )

    # ======== PART V   - rollback changes (use original content) in file and upload it again
    with gzip.open(file_path_v1, mode="r") as f:
        file_to_upload = f.read().decode("utf-8")
        with baku_s3.open(fixture_path, mode="w") as f_out:
            f_out.write(file_to_upload)

    pipeline_5th_run = load_pipeline(
        pipeline_path=pipeline_path,
        pipeline_parameters={},
        config=config,
        logger=logger,
    )

    pipeline_5th_run_result = pipeline_5th_run.run()
    assert_results(
        pipeline_run_result=pipeline_5th_run_result,
        expected_s3_catalog_files_amount=3,
        expected_s3_files_ready_to_import=1,
    )

    # Clean localstack
    baku_s3.delete(fixture_path)

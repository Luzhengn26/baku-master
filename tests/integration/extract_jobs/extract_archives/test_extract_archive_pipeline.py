"""Test file extraction and transformation."""

# Python Standard Library
import pathlib
import zipfile

# Baku Dependencies
from baku.pipeline import load_pipeline
from baku.state import SUCCESS


def test_run_extract_archive_pipeline(config, logger, baku_db, reset_baku_db, baku_s3, baku_catalog):
    """Test the ExtractFileJob successfully downloads a file and catalogs it. Test also validates file contents."""
    current_path = pathlib.Path(__file__).parent
    pipeline_path = current_path / "test-archive-extract.yaml"
    file_path_v1 = current_path / "Office_archive_123456.zip"
    destination_file_path = "s3://n26-etl-local/other/Office_archive_123456.zip"

    with zipfile.ZipFile(file_path_v1, "r") as zip_ref:
        files_in_archive = zip_ref.infolist()
        files_in_archive_count = len(files_in_archive)
        with zip_ref.open(files_in_archive[0], "r") as zipped_file:
            zipped_file_name = files_in_archive[0].orig_filename
            zipped_file_content = zipped_file.read().decode("utf-8")

    # upload archive to LocalStack
    with open(str(file_path_v1), mode="rb") as f_in:
        with baku_s3.open(str(destination_file_path), mode="wb") as f_out:
            f_out.write(f_in.read())

    pipeline_run = load_pipeline(
        pipeline_path=pipeline_path,
        pipeline_parameters={},
        config=config,
        logger=logger,
    )

    pipeline_run_result = pipeline_run.run()
    assert pipeline_run_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_run_result}"

    file_catalog_output_files = baku_catalog.run_query(
        query=f"""
            SELECT file_uri
            FROM {baku_catalog.file_catalog_table}
            WHERE pipeline_id = %(pipeline_id)s
        """,
        query_variables={"pipeline_id": pipeline_run.id},
    )
    assert len(file_catalog_output_files) == 1, (
        f"expected 1 file written to file_catalog, "
        f"got {len(file_catalog_output_files)}: {file_catalog_output_files}"
    )

    # Check all files from archive have been extracted and uploaded
    s3_catalog_output_archive_files = baku_catalog.get_s3_files_to_process(
        source_pipeline_name=pipeline_run.name, source_job_name=["extract-archive-files"], max_files_per_batch=1000
    )
    assert (
        len(s3_catalog_output_archive_files) == files_in_archive_count
    ), f"expected {files_in_archive_count} file written to s3_catalog, got {len(s3_catalog_output_archive_files)}"

    # Validate content of uploaded file (1 out of N)
    s3_file = [content[2] for content in s3_catalog_output_archive_files if content[2].endswith(zipped_file_name)][0]
    with baku_s3.open(s3_file, mode="r", encoding="utf-8") as f_uploaded:
        f_uploaded_content = f_uploaded.read()
        assert f_uploaded_content == zipped_file_content, (
            "Contents of uploaded and zipped files do not match. "
            f"Expected: {zipped_file_content}, Got: {f_uploaded_content}"
        )

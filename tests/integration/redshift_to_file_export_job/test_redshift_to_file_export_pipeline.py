# Python Standard Library
import logging
import pathlib

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.pipeline import load_pipeline
from baku.state import SUCCESS


@pytest.mark.parametrize("destination_service", ["baku_s3_other", "baku_s3_another"])
def test_redshift_to_file_export_pipeline(
    destination_service: str, baku_s3, config, logger: logging.Logger, baku_db, reset_baku_db
):
    current_path = pathlib.Path(__file__).parent
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/extract-pipeline.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline.pipeline_config["jobs"]["export-audit-log"]["destination"]["service_name"] = destination_service
    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result['state']}"

    # Get the file paths from s3 catalog
    files_in_catalog = baku_db.execute(
        f"""
            SELECT file_path
            FROM baku_catalog.s3_catalog
            WHERE pipeline_id = '{pipeline.id}';
        """
    )
    files_in_catalog = list(files_in_catalog)[0]
    archive_file_prefix = (
        f"s3://{baku_s3.bucket_name}/{baku_s3.default_prefix}/{pipeline.name}/export-audit-log/archive/"
    )
    archive_files = [f for f in baku_s3.list() if pipeline.id in f]
    assert [
        f for f in archive_files if not f.startswith(archive_file_prefix)
    ] == [], "There are files with unexpected prefixes in the archive folder"
    assert [
        f for chunks in files_in_catalog for f in chunks if not f.startswith("s3://")
    ] == [], "There are files with unexpected prefixes in s3 catalog"

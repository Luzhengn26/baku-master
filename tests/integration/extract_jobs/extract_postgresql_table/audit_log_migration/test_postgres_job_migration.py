# Python Standard Library
import pathlib

# Baku Dependencies
from baku.jobs.transform_raw_file.decoders.decode_csv import decode as decode_csv
from baku.pipeline import load_pipeline
from baku.state import SUCCESS

"""
This test is about migrating ExtractPostgreSQLTableJob auditing.audit_log_dml pipelines to use the new job
ExtractPostgreSQLAuditLogJob. The problem is the `fetch_start` and `fetch_end` data formats are not compatible.

This is achieved via writing the fetch_end metadata to an additional column during relevant ExtractPostgreSQLTableJob
runs that is in a format that can be read by ExtractPostgreSQLAuditLogJob.
"""


def test_extract_job_migration(
    config, logger, reset_baku_db, baku_db, baku_s3, write_source_db_data, source_table_columns, audit_log_test_data
):
    """Test that the 'tbl_name' filter successfully filters out other tables. Used for audit log extraction"""

    target_table = "pairing_confirmation"
    current_path = pathlib.Path(__file__).parent

    pipeline_ids = []
    # this pipeline reflects existing jobs we need to migrate
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/extract-postgresql-table-job-pipeline.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result['state']}"

    pipeline_ids.append(pipeline.id)

    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/extract-postgresql-audit-log-job-pipeline.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result['state']}"

    pipeline_ids.append(pipeline.id)
    # Get output path from the catalog.
    files = baku_db.execute(
        f"""
            SELECT file_path
            FROM baku_catalog.s3_catalog
            WHERE pipeline_id in ('{pipeline_ids[0]}', '{pipeline_ids[1]}')
            AND file_path like '%{target_table}%';
        """
    )
    files = list(files)[0]

    # Read output and compare with espected results.
    s3_content = []
    for file in files:
        file_path = file[0]
        with baku_s3.open(uri=file_path) as output:
            next(output)  # Skip header
            for line in output:
                parsed, run_time = decode_csv(
                    msg=line.encode("ascii"),
                    delimiter="\t",
                    nullchar="\\N",
                    fields=source_table_columns,
                    quotechar='"',
                    quoting=0,
                )
                s3_content += [parsed]

    s3_content = sorted(s3_content, key=lambda row: int(row["event_id"]))
    assert s3_content == [row for row in audit_log_test_data if row["tbl_name"] == "pairing_confirmation"]

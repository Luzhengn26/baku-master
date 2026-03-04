# Python Standard Library
import pathlib

# Baku Dependencies
from baku.jobs.transform_raw_file.decoders.decode_csv import decode as decode_csv
from baku.pipeline import load_pipeline

""" The TransformRawFileJob is not related to this test but it's a common job used to read CSV files.
    This test uses the same CSV decoder to make sure it will read the file in the same way
    other jobs in Baku would.

    TODO: The CSV decoding could be a more generic module outside the TransformRawFileJob.
"""


def test_extract_only_selected_tables(
    config, logger, reset_baku_db, baku_db, baku_s3, write_source_db_data, source_table_columns, audit_log_test_data
):
    """Test that the 'tbl_name' filter successfully filters out other tables. Used for audit log extraction"""
    current_path = pathlib.Path(__file__).parent

    # Run a test pipeline with the extract job
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/pipeline_from_psql_table_to_s3.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    target_table = "pairing_confirmation"
    pipeline.pipeline_config["jobs"]["extract-postgresql-test-table"]["params"]["input"]["source_where_conditions"] = [
        f"tbl_name ILIKE '%{target_table}%'"
    ]
    pipeline.run()

    # Get output path from the catalog.
    files = baku_db.execute(
        f"""
            SELECT file_path
            FROM baku_catalog.s3_catalog
            WHERE pipeline_id = '{pipeline.id}' AND file_path like '%{target_table}%';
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

# Python Standard Library
import csv
import pathlib
import random
import string

# Baku Dependencies
from baku.pipeline import load_pipeline

"""
Context of this test is about loading large JSON fields into a SUPER data type on Redshift
https://docs.aws.amazon.com/redshift/latest/dg/r_SUPER_type.html

We want the CSV to support 1MB field size for large JSONB values

"""


def test_extract_large_jsonb_column(
    config,
    logger,
    baku_db,
    baku_s3,
    reset_source_db,
    reset_baku_db,
    load_fixtures_on_source_db,
    external_psql_source,
    baku_catalog,
):
    current_path = pathlib.Path(__file__).parent

    string_length = 1_000_000
    very_long_string = "".join(random.choices(string.ascii_uppercase + string.digits, k=string_length))

    jsonb_data = (
        "{" + f'"id": "100", "pin_hash": "{very_long_string}", "updated": "2020-02-18T16:56:56.960739+00:00"' + "}"
    )
    query_str = f"""
    INSERT INTO auditing.audit_log_dml (event_id, rev_timestamp, tbl_schema, tbl_name, operation, session_username, client_query, row_data)
    VALUES
    (26, '2020-02-18 16:56:56.961314', 'public', 'pin', 'I', null, null, '{jsonb_data}');
    """
    external_psql_source.execute(query_str)

    # check the length in postgres
    query_str = "SELECT event_id, pg_column_size(row_data), pg_size_pretty(pg_column_size(row_data)::BIGINT) FROM auditing.audit_log_dml WHERE event_id = 26;"
    result = external_psql_source.execute(query_str)
    data = list(result)[0]
    assert data[0][1] > string_length

    external_psql_source.close()

    # now that we have large column, try to run the pipeline
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/pipeline_from_psql_with_transform.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline.run()

    files_to_load = baku_catalog.get_s3_files_to_process(
        source_pipeline_name="Test_PostgreSQL_Large_JSONB_Column",
        source_job_name=["transform-raw-to-csv"],
        max_files_per_batch=20,
    )

    csv.field_size_limit(1_100_000)

    for f in files_to_load:
        with baku_s3.open(uri=f[2]) as csvfile:
            for row in csv.DictReader(csvfile, delimiter="\t", quotechar='"'):
                if row["event_id"] == "26":
                    assert row["row_data.pin_hash"] == very_long_string

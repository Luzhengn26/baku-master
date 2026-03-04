# Python Standard Library
import csv
import pathlib

# Third Party Dependencies
from psycopg2.extras import RealDictCursor, execute_values

# Baku Dependencies
from baku.pipeline import load_pipeline


def test_audit_log_partition_extraction(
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
    """Test edge case for if we have more than "batch_size" records in a single partition"""
    pipeline_path = pathlib.Path(__file__).parent
    pipeline = load_pipeline(
        pipeline_path=f"{pipeline_path}/pipeline_audit_log_import.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )

    batch_size = pipeline.pipeline_config["jobs"]["extract-postgresql-test-table"]["params"]["input"]["batch_size"]

    jsonb_data = '{"id": 1, "status": "PAIRING"}'

    # insert more than batch size number of records in 2020_02_18 partition
    n_rows = int(batch_size) + 500
    data_template = [
        (i, i, "2020-02-18 16:50:25.611893+00:00", 1582044625612, 1582044626, "public", "device", "I", jsonb_data)
        for i in range(1, n_rows + 1)
    ]
    assert len(data_template) == n_rows
    sql = """INSERT INTO auditing.audit_log_dml (
                event_id,
                event_id_integer,
                rev_timestamp,
                rev_timestamp_int_ms,
                rev_timestamp_int,
                tbl_schema,
                tbl_name,
                operation,
                row_data
            )
            VALUES %s
        """

    source_conn = external_psql_source.connect()
    cursor = source_conn.cursor(cursor_factory=RealDictCursor)

    execute_values(cursor, sql, argslist=data_template)
    source_conn.commit()

    # insert some rows to the 2020_02_19 partition
    rows_next_day = 100
    data_template = [
        (i, i, "2020-02-19 16:50:25.611893+00:00", 1582044625612, 1582044626, "public", "device", "I", jsonb_data)
        for i in range(n_rows + 1, n_rows + 1 + rows_next_day)
    ]
    n_rows += rows_next_day
    execute_values(cursor, sql, argslist=data_template)
    source_conn.commit()

    # confirm n_rows inserts
    cursor.execute("SELECT COUNT(*) AS n FROM auditing.audit_log_dml;")
    rows = cursor.fetchone()
    assert rows["n"] == n_rows, f"got {rows}"

    source_conn.close()
    external_psql_source.close()

    pipeline.run()

    # we need to test that the pipeline doesn't move on to the next partition without completing the first

    pipeline_2 = load_pipeline(
        pipeline_path=f"{pipeline_path}/pipeline_audit_log_import.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline_2.run()

    # Run the test pipeline with the extract job
    files_to_load = baku_catalog.get_s3_files_to_process(
        source_pipeline_name="Test_PostgreSQL_Extract",
        source_job_name=["extract-postgresql-test-table"],
        max_files_per_batch=50,
    )
    assert files_to_load[1][3] == n_rows

    event_ids = set()
    for f in files_to_load:
        with baku_s3.open(uri=f[2]) as csvfile:
            for row in csv.DictReader(csvfile, delimiter="\t", quotechar='"'):
                event_ids.add(int(row["event_id"]))

    assert min(event_ids) == 1
    assert max(event_ids) == n_rows
    assert len(event_ids) == n_rows

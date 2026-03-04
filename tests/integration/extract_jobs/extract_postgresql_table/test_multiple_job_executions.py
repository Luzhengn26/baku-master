# Python Standard Library
import csv
import pathlib
from datetime import datetime, timedelta
from itertools import chain
from random import randint

# Baku Dependencies
from baku.pipeline import load_pipeline
from baku.state import SUCCESS

# TODO: simplify this test


def run_extract_pipeline(config, logger, batch_size):
    current_path = pathlib.Path(__file__).parent
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/pipeline_from_psql_table_to_s3.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline.pipeline_config["jobs"]["extract-postgresql-test-table"]["params"]["input"]["source_where_conditions"] = [
        "tbl_name ILIKE '%device%'"
    ]
    pipeline.pipeline_config["jobs"]["extract-postgresql-test-table"]["params"]["input"]["batch_size"] = batch_size
    pipeline_result = pipeline.run()
    return pipeline_result["state"]


def test_multiple_extract_from_psql_table_to_s3(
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
    """Test a pipeline with the job ExtractPostgreSQLTableJob works"""

    external_psql_source.execute("TRUNCATE auditing.audit_log_dml;")
    rev_timestamp = datetime(year=2020, month=2, day=18, hour=12, minute=0, second=2, microsecond=262626)
    n_rows = 350
    jsonb_data = '{"id": 1, "status": "PAIRING"}'
    fixtures_output_event_ids = []
    for i in range(1, n_rows + 1):
        rev_timestamp += timedelta(minutes=randint(0, 5), seconds=randint(0, 20), microseconds=randint(2626, 100000))

        # every x iterations add a much larger time jump
        # this will cause the fetch_end loop of some jobs to not find records due to the large time gap
        if i % 50 == 0:
            rev_timestamp += timedelta(days=3)

        rev_timestamp_int_ms = int(rev_timestamp.timestamp() * 1000)
        rev_timestamp_int = int(rev_timestamp.timestamp())

        query_string = f"""
            INSERT INTO auditing.audit_log_dml (event_id, event_id_integer, rev_timestamp,rev_timestamp_int_ms,rev_timestamp_int, tbl_schema, tbl_name, operation, row_data)
            VALUES
                ({i}, {i}, '{rev_timestamp}', {rev_timestamp_int_ms}, {rev_timestamp_int}, 'public', 'device', 'I', '{jsonb_data}')
        """
        external_psql_source.execute(query_string)
        fixtures_output_event_ids.append(i)

    assert fixtures_output_event_ids == list(range(1, n_rows + 1))  # make sure test is correctly configured
    external_psql_source.close()

    batch_size = 100
    current_rows_fetched = 0
    iter = 0
    while current_rows_fetched < n_rows and iter <= 5:
        pipeline_result = run_extract_pipeline(config=config, logger=logger, batch_size=batch_size)
        assert pipeline_result == SUCCESS, f"Unexpected pipeline result: {pipeline_result['state']}"
        result = baku_db.execute("SELECT SUM(num_records) FROM baku_catalog.rdbms_catalog;")
        data = list(result)[0][0]
        current_rows_fetched = data[0] if data[0] else 0
        iter += 1

    assert current_rows_fetched == n_rows

    files_to_load = baku_catalog.get_s3_files_to_process(
        source_pipeline_name="Test_PostgreSQL_Extract",
        source_job_name=["extract-postgresql-test-table"],
        max_files_per_batch=50,
    )
    transform_output_event_ids = list()
    for f in files_to_load:
        query = f"SELECT metadata FROM baku_catalog.s3_catalog WHERE id = {f[0]}"
        data = list(chain.from_iterable(baku_db.execute(query)))
        file_fetch_start = datetime.fromisoformat(data[0][0]["fetch_start"])
        file_fetch_end = datetime.fromisoformat(data[0][0]["fetch_end"])
        with baku_s3.open(uri=f[2]) as csvfile:
            for row in csv.DictReader(csvfile, delimiter="\t", quotechar='"'):
                row_event_id = int(row["event_id"])
                # every CSVs fetch-column values must be within the metadata ranges saved to catalog
                assert (
                    file_fetch_start <= datetime.fromisoformat(row["rev_timestamp"]) <= file_fetch_end
                ), f"file_start: {file_fetch_start}. file_end: {file_fetch_end}, row_value: {row['rev_timestamp']}"
                transform_output_event_ids.append(row_event_id)

    inputs = set(fixtures_output_event_ids)
    missing_ids = [x for x in transform_output_event_ids if x not in inputs]
    assert missing_ids == list()
    assert fixtures_output_event_ids == transform_output_event_ids

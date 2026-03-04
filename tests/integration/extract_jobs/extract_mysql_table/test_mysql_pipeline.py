# Python Standard Library
import csv
import pathlib
import time
from datetime import UTC, datetime

# Baku Dependencies
from baku.pipeline import load_pipeline
from baku.state import SUCCESS


def test_01_extract_rows_from_mysql(baku_s3, config, logger, baku_catalog, setup_source_db, reset_baku_db, n_records):
    """Test that the job can fetch data from a MySQL source database"""
    time.sleep(2)
    current_path = pathlib.Path(__file__).parent
    for _ in range(2):
        pipeline = load_pipeline(
            pipeline_path=f"{current_path}/test_mysql_extract.yaml",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )
        pipeline_result = pipeline.run()
        assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"

    extracted_files = baku_catalog.get_s3_files_to_process(
        source_pipeline_name="Baku_Local_Test_Mysql_Extract",
        source_job_name=["extract-mysql-test-table"],
        max_files_per_batch=20,
    )
    num_records_extracted = max(f[3] for f in extracted_files)
    assert num_records_extracted == n_records, f"expected to extract {n_records}, got {num_records_extracted}"

    total_count = 0
    id_entries = set()
    for s3_file in extracted_files:
        path = s3_file[2] if "s3://" in s3_file[2] else f"s3://{s3_file[1]}/{s3_file[2]}"
        with baku_s3.open(path, mode="r") as f:
            for row in csv.reader(f.read().splitlines(), delimiter="\t"):
                total_count += 1
                id_entries.add(row[0])
    assert total_count == n_records, f"Total records extracted: {total_count} must equal {n_records}"
    assert len(id_entries) == n_records, f"Unique records extracted: {len(id_entries)} must equal {n_records}"
    assert num_records_extracted == total_count, (
        f"Number of records in catalog {num_records_extracted} " f"must match actual records: {total_count}"
    )


# TODO: currently test_02 depends on test_01 to be run first. This currently works by order of the test names
def test_02_extract_updated_rows_from_mysql(
    baku_s3, logger, config, baku_catalog, external_mysql_source_connection, n_records
):
    """Test that the pipeline correctly fetches updated rows from the source database"""
    connection = external_mysql_source_connection.connect()
    cursor = connection.cursor()
    cursor.execute("DROP TRIGGER IF EXISTS `test26`.`test_table_set_ts_on_update`;")
    cursor.execute("UPDATE `test26`.`test_table` SET `UPDATED_ETL` = NOW(6) WHERE RAND() < 0.5;")
    connection.commit()

    db_time = datetime.now(tz=UTC)
    current_path = pathlib.Path(__file__).parent
    # wait for `source_latency` time to elapse after the updates have been run.
    # otherwise the pipeline will exclude the new data for being updated too recently.
    time.sleep(2)
    for _ in range(2):
        pipeline = load_pipeline(
            pipeline_path=f"{current_path}/test_mysql_extract.yaml",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )
        pipeline_result = pipeline.run()
        assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"

    extracted_files = baku_catalog.get_s3_files_to_process(
        source_pipeline_name="Baku_Local_Test_Mysql_Extract",
        source_job_name=["extract-mysql-test-table"],
        max_files_per_batch=20,
    )
    # subtract n_records because the number returned is cumulative and ordered from oldest to newest
    new_num_records_extracted = max(f[3] for f in extracted_files if f[5] > db_time) - n_records
    assert (
        new_num_records_extracted < n_records
    ), f"expected to extract more than {n_records}, got {new_num_records_extracted}"

    total_count = 0
    id_entries = set()
    updated_id_entries = set()
    for s3_file in extracted_files:
        path = s3_file[2] if "s3://" in s3_file[2] else f"s3://{s3_file[1]}/{s3_file[2]}"
        with baku_s3.open(path, mode="r") as f:
            for row in csv.reader(f.read().splitlines(), delimiter="\t"):
                total_count += 1
                id_entries.add(row[0])
                if s3_file[5] > db_time:
                    # records extracted by latest run are indicates by this
                    updated_id_entries.add(row[0])

    assert total_count > n_records
    assert len(updated_id_entries) < n_records  # we updated a subset
    assert len(id_entries) == n_records

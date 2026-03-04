"""
Tests cover an edge case when the pipeline fails to extract the recent updates on the source due to insufficient
microseconds precision of the python datetime.datetime object.

Problem.
The python datetime.datetime object stores up to 6 digits that represent the microseconds.
For example: "2023-11-08 10:01:31.753000"

MSSQL server in turn, stores in the column with type datetime2 up to 8 digits in microseconds.
For example: "2023-11-08 10:01:31.75300001"

Given these limitations, the datetime2 in MSSQL with value "2023-11-08 10:01:31.75300001" (8 digits)
will be rounded to "2023-11-08 10:01:31.753000" (6 digits) by pyodbc after select in order to be represented by
python datetime.datetime object.

Therefore, we receive no rows, when we try to extract the data by a query:
SELECT *
FROM [test_schema_20231109171403410388_iaf].[events_edge_case_datetime2]
    WHERE [UPDATED_ETL] > '2023-11-08 10:01:31.520000'
      AND [UPDATED_ETL] <= '2023-11-08 10:01:31.753000'
ORDER BY [UPDATED_ETL] ASC

Since the original upper bound (fetch_end) "2023-11-08 10:01:31.75300001" is cut to '2023-11-08 10:01:31.753000'

Solution.
We artificially add 1 microsecond to the upper bound (fetch_end) to ensure that the latest changes will be collected by
data extraction query
"""

# Python Standard Library
import datetime as dt
import json
import logging
import pathlib
from collections.abc import Callable
from typing import Any
from unittest.mock import patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.catalog import CatalogHandler
from baku.jobs import ExtractMSSQLTableJob
from baku.pipeline import load_pipeline
from baku.state import FAILED, SUCCESS
from tests.integration.conftest import load_fixture, read_rows


@pytest.mark.parametrize(
    "source_table_name, job_input_parameters",
    [
        (
            "events_edge_case_datetime2",
            {
                "fetch_column_type": "datetime2",
                "source_latency_interval_seconds": 60,
                "default_fetch_start": "'2010-01-01 00:00:00.12345'",
            },
        ),
    ],
)
def test_extract_rows_from_mssql_edge_case_datetime2_positive_scenario(
    source_table_name: str,
    job_input_parameters: dict[str, Any],
    baku_s3,
    config,
    logger: logging.Logger,
    baku_catalog: CatalogHandler,
    baku_db: CatalogHandler,
    setup_and_reset_mssql_db: Callable,
    random_schema: str,
    tmp_path: pathlib.Path,
    reset_baku_db: Callable,
    batch_size: int = 11,
):
    """
    Check that our workaround (added 1 microsecond to the fetch_end) for the edge case does work
    """
    current_path = pathlib.Path(__file__).parent
    pipeline_config_fixture: str = "test_mssql_extract.yaml"
    expected_rows: list[dict[str, Any]] = json.loads(load_fixture(f"fixtures/expectations/{source_table_name}.json"))
    n_rows = len(expected_rows)
    fetch_column_name = "UPDATED_ETL"

    with setup_and_reset_mssql_db(fixtures_for_setup=[(f"{source_table_name}.sql", None)]):
        job_input_parameters.update(
            {"source_schema_name": random_schema, "source_table_name": source_table_name, "batch_size": batch_size}
        )
        pipeline = load_pipeline(
            pipeline_path=f"{current_path}/fixtures/pipelines/{pipeline_config_fixture}",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )
        source_job_name = "extract-mssql-test-table"
        for k, v in job_input_parameters.items():
            pipeline.pipeline_config["jobs"][source_job_name]["params"]["input"][k] = v
        pipeline_name = pipeline.pipeline_config["name"]

    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result['state']}"

    extracted_files = baku_catalog.get_s3_files_to_process(
        source_pipeline_name=pipeline_name,
        source_job_name=[source_job_name],
        max_files_per_batch=20,
    )
    all_rows_from_s3 = list(read_rows(baku_s3, "|", extracted_files))

    # check that the extracted rows are equal to the expected rows
    all_rows_without_batch_id = [{k: v for k, v in r.items() if k != "batch_id"} for r in all_rows_from_s3]
    all_rows_without_batch_id_sorted = sorted(all_rows_without_batch_id, key=lambda x: x[fetch_column_name])
    expected_rows_sorted = sorted(expected_rows, key=lambda x: x[fetch_column_name])
    assert all_rows_without_batch_id_sorted == expected_rows_sorted

    # check the number of batches
    expected_number_of_batches = 1
    unique_batch_ids = {r["batch_id"] for r in all_rows_from_s3}
    assert (
        len(unique_batch_ids) == expected_number_of_batches
    ), f"Number of batches: {len(unique_batch_ids)} must be equal to {expected_number_of_batches}"

    # check metadata in baku_catalog
    num_records_extracted = max(f[3] for f in extracted_files)
    assert num_records_extracted == n_rows, f"expected to extract {n_rows}, got {num_records_extracted}"
    assert len(extracted_files) == expected_number_of_batches


@pytest.mark.parametrize(
    "source_table_name, job_input_parameters",
    [
        (
            "events_edge_case_datetime2",
            {
                "fetch_column_type": "datetime2",
                "source_latency_interval_seconds": 60,
                "default_fetch_start": "'2010-01-01 00:00:00.12345'",
            },
        ),
    ],
)
def test_extract_rows_from_mssql_edge_case_expected_exception(
    source_table_name: str,
    job_input_parameters: dict[str, Any],
    baku_s3,
    config,
    logger: logging.Logger,
    baku_catalog: CatalogHandler,
    baku_db: CatalogHandler,
    setup_and_reset_mssql_db: Callable,
    random_schema: str,
    tmp_path: pathlib.Path,
    reset_baku_db: Callable,
    batch_size: int = 11,
):
    """
    Check that without our workaround (added 1 microsecond to the fetch_end) the edge does occur
    """
    current_path = pathlib.Path(__file__).parent
    pipeline_config_fixture: str = "test_mssql_extract.yaml"

    with setup_and_reset_mssql_db(fixtures_for_setup=[(f"{source_table_name}.sql", None)]):
        job_input_parameters.update(
            {"source_schema_name": random_schema, "source_table_name": source_table_name, "batch_size": batch_size}
        )
        pipeline = load_pipeline(
            pipeline_path=f"{current_path}/fixtures/pipelines/{pipeline_config_fixture}",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )
        source_job_name = "extract-mssql-test-table"
        for k, v in job_input_parameters.items():
            pipeline.pipeline_config["jobs"][source_job_name]["params"]["input"][k] = v

    # emulate the situation when the fix is not applied
    with patch.object(
        ExtractMSSQLTableJob,
        "_get_fetch_end",
        return_value=dt.datetime.strptime("2023-11-08 10:01:31.753000", "%Y-%m-%d %H:%M:%S.%f"),
    ):
        pipeline_result = pipeline.run()
        assert pipeline_result["state"] == FAILED, f"Unexpected pipeline result: {pipeline_result['state']}"
        with pytest.raises(AttributeError, match="'NoneType' object has no attribute 'keys'"):
            raise pipeline_result["exception"].args[1]


@pytest.mark.parametrize(
    "source_table_name, job_input_parameters",
    [
        (
            "events_edge_case_datetime2",
            {
                "fetch_column_type": "datetime2",
                "source_latency_interval_seconds": 60,
                "default_fetch_start": "'2010-01-01 00:00:00.12345'",
            },
        ),
    ],
)
def test_extract_rows_from_mssql_edge_case_sequential_runs(
    source_table_name: str,
    job_input_parameters: dict[str, Any],
    baku_s3,
    config,
    logger: logging.Logger,
    baku_catalog: CatalogHandler,
    baku_db: CatalogHandler,
    setup_and_reset_mssql_db: Callable,
    random_schema: str,
    tmp_path: pathlib.Path,
    reset_baku_db: Callable,
    batch_size: int = 11,
):
    """
    Check that two consecutive runs of the pipelines extract data without overlaps and duplicates.
    """
    current_path = pathlib.Path(__file__).parent
    pipeline_config_fixture: str = "test_mssql_extract.yaml"
    db = "master"
    expected_rows_from_pipeline_1 = [
        {
            "event_uid": "e899551e-f801-44b3-9fd1-1eba0335c47f",
            "event_value": "59.64",
            "UPDATED_ETL": "2023-09-04 16:54:28.323002",
        },
        {
            "event_uid": "312a603c-e455-3b21-bc47-5bd80a0dbmed",
            "event_value": "15.81",
            "UPDATED_ETL": "2023-11-08 10:01:31.753001",
        },
        {
            "event_uid": "412a603c-e455-4b28-ac46-4bd90a0dbeef",
            "event_value": "1.81",
            "UPDATED_ETL": "2023-11-08 10:01:31.753001",
        },
    ]
    expected_rows_from_pipeline_2 = [
        {
            "event_uid": "83b200d1-1eeb-4c7e-9049-5d13f3c66cd4",
            "event_value": "2.45",
            "UPDATED_ETL": "2023-11-08 10:01:31.753003",
        },
        {
            "event_uid": "55b20021-3eev-5c7e-9024-5613f3c43cd4",
            "event_value": "5.41",
            "UPDATED_ETL": "2023-11-08 10:01:31.753004",
        },
    ]
    with setup_and_reset_mssql_db() as cursor:
        initial_load = f"""
        CREATE TABLE {db}.{random_schema}.{source_table_name}  (
            event_uid        VARCHAR(36) NOT NULL,
            event_value      DECIMAL(4, 2) NOT NULL,
            UPDATED_ETL      DATETIME2 NOT NULL
        );
        INSERT INTO {db}.{random_schema}.events_edge_case_datetime2 (
            event_uid,
            event_value,
            UPDATED_ETL
        )
        VALUES
          ('e899551e-f801-44b3-9fd1-1eba0335c47f', 59.64, '2023-09-04 16:54:28.3230021'),
          ('312a603c-e455-3b21-bc47-5bd80a0dbmed', 15.81, '2023-11-08 10:01:31.7530018'),
          ('412a603c-e455-4b28-ac46-4bd90a0dbeef', 1.81, '2023-11-08 10:01:31.7530019');
        """
        cursor.execute(initial_load)
        cursor.commit()
        source_job_name = "extract-mssql-test-table"
        job_input_parameters.update(
            {"source_schema_name": random_schema, "source_table_name": source_table_name, "batch_size": batch_size}
        )
        pipeline_1 = load_pipeline(
            pipeline_path=f"{current_path}/fixtures/pipelines/{pipeline_config_fixture}",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )
        for k, v in job_input_parameters.items():
            pipeline_1.pipeline_config["jobs"][source_job_name]["params"]["input"][k] = v
        pipeline_name = pipeline_1.pipeline_config["name"]

        pipeline_1_result = pipeline_1.run()
        assert pipeline_1_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_1_result['state']}"

        # insert new rows with minimal distance compared to the rows existed in the source
        # by the time of first extraction
        # previous:        '2023-11-08 10:01:31.7530019' (supposed to be extracted by pipeline 1)
        # newly inserted:  '2023-11-08 10:01:31.7530030' (supposed to be extracted by pipeline 2)
        insert_fresh_updates = f"""
        INSERT INTO {db}.{random_schema}.{source_table_name} (
            event_uid,
            event_value,
            UPDATED_ETL
        )
        VALUES
        ('83b200d1-1eeb-4c7e-9049-5d13f3c66cd4', 2.45, '2023-11-08 10:01:31.7530030'),
        ('55b20021-3eev-5c7e-9024-5613f3c43cd4', 5.41, '2023-11-08 10:01:31.7530041');
        ;
        """
        cursor.execute(insert_fresh_updates)
        cursor.commit()
        pipeline_2 = load_pipeline(
            pipeline_path=f"{current_path}/fixtures/pipelines/{pipeline_config_fixture}",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )
        for k, v in job_input_parameters.items():
            pipeline_2.pipeline_config["jobs"][source_job_name]["params"]["input"][k] = v

        pipeline_2_result = pipeline_2.run()
        assert pipeline_2_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_2_result['state']}"
    extracted_files = sorted(
        baku_catalog.get_s3_files_to_process(
            source_pipeline_name=pipeline_name,
            source_job_name=[source_job_name],
            max_files_per_batch=20,
        ),
        key=lambda x: x[5],
    )
    all_rows_from_pipeline_1 = list(read_rows(baku_s3, "|", [extracted_files[0]]))
    all_rows_from_pipeline_2 = list(read_rows(baku_s3, "|", [extracted_files[1]]))

    all_rows_from_pipeline_1_without_batch_id = [
        {k: v for k, v in r.items() if k != "batch_id"} for r in all_rows_from_pipeline_1
    ]
    all_rows_from_pipeline_2_without_batch_id = [
        {k: v for k, v in r.items() if k != "batch_id"} for r in all_rows_from_pipeline_2
    ]

    assert all_rows_from_pipeline_1_without_batch_id == expected_rows_from_pipeline_1
    assert all_rows_from_pipeline_2_without_batch_id == expected_rows_from_pipeline_2

# Python Standard Library
import datetime as dt
import json
import logging
import pathlib
from collections.abc import Callable
from typing import Any

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.catalog import CatalogHandler
from baku.pipeline import load_pipeline
from baku.state import SUCCESS
from tests.integration.conftest import load_fixture, read_rows

default_fetch_start_is_high = [
    ################################################################################################################
    # fetch_column type is time related
    ################################################################################################################
    # in config fetch_column_type: timestamp, datetime2 in source table ddl
    (
        "events_datetime2",
        {
            "fetch_column_type": "datetime2",
            "source_latency_interval_seconds": 1,
            "default_fetch_start": "'9999-12-31 00:00:00.12345'",
        },
        "2009-01-01 00:00:00.12345",
        "2009-02-01 00:00:00.12345",
        "2009-02-01 00:00:00.12345",
    ),
    # in config fetch_column_type: int, integer in source table ddl, epoch sec
    (
        "events_integer_epoch_sec",
        {
            "fetch_column_type": "int",
            "source_latency_interval_seconds": 1,
            "default_fetch_start": 9999999999,
        },
        1,
        1262304000,
        1262304000,
    ),
    # in config fetch_column_type: int, bigint in source table ddl, epoch ms
    (
        "events_bigint_epoch_ms",
        {
            "fetch_column_type": "int",
            "source_latency_interval_seconds": 1,
            "default_fetch_start": 9999999999999,
        },
        1252304000000,
        1262304000000,
        None,
    ),
    ################################################################################################################
    # fetch_column type is incremental integer
    ################################################################################################################
    # in config fetch_column_type: int, bigint in source table ddl, simple incremental
    (
        "events_bigint_incremental",
        {
            "fetch_column_type": "int",
            "source_latency_interval_seconds": None,
            "default_fetch_start": 9223372036854775807,
        },
        0,
        12,
        None,
    ),
]

prev_fetch_end_is_high = [
    ################################################################################################################
    # fetch_column type is time related
    ################################################################################################################
    # in config fetch_column_type: timestamp, datetime2 in source table ddl
    (
        "events_datetime2",
        {
            "fetch_column_type": "datetime2",
            "source_latency_interval_seconds": 1,
            "default_fetch_start": "'2010-01-01 00:00:00.12345'",
        },
        "2010-01-01 00:00:00.12345",
        "9999-12-31 00:00:00.12345",
        "9999-12-31 00:00:00.12345",
    ),
    # in config fetch_column_type: int, integer in source table ddl, epoch sec
    (
        "events_integer_epoch_sec",
        {
            "fetch_column_type": "int",
            "source_latency_interval_seconds": 1,
            "default_fetch_start": 1262304000,
        },
        1,
        9999999988,
        9999999999,
    ),
    # in config fetch_column_type: int, bigint in source table ddl, epoch ms
    (
        "events_bigint_epoch_ms",
        {
            "fetch_column_type": "int",
            "source_latency_interval_seconds": 1,
            "default_fetch_start": 1262304000000,
        },
        1,
        9999999999999,
        None,
    ),
    ################################################################################################################
    # fetch_column type is incremental integer
    ################################################################################################################
    # in config fetch_column_type: int, bigint in source table ddl, simple incremental
    (
        "events_bigint_incremental",
        {
            "fetch_column_type": "int",
            "source_latency_interval_seconds": None,
            "default_fetch_start": 0,
        },
        1,
        9223372036854775807,
        None,
    ),
]


@pytest.mark.parametrize(
    "source_table_name, job_input_parameters, prev_fetch_start, prev_fetch_end, prev_latency", prev_fetch_end_is_high
)
def test_full_load_false_with_previous_runs_metadata_in_catalogue(
    source_table_name: str,
    job_input_parameters: dict[str, Any],
    prev_fetch_start: int | dt.datetime,
    prev_fetch_end: int | dt.datetime,
    prev_latency: dt.datetime | None,
    baku_s3,
    config,
    logger: logging.Logger,
    baku_catalog: CatalogHandler,
    setup_and_reset_mssql_db: Callable,
    random_schema: str,
    tmp_path: pathlib.Path,
    reset_baku_db: Callable,
    batch_size: int = 11,
):
    """
    Test that checks full_load=False extract from MSSQL source database.
    In the setup phase we insert a metadata in the catalogue, that emulates previous run. The fetch_end in the
    previous run is set up bigger than any value in source fetch_column, like we consumed everything already, thus
    nothing should be extracted
    """
    current_path = pathlib.Path(__file__).parent
    pipeline_config_fixture: str = "test_mssql_extract.yaml"
    extract_job_name = "extract-mssql-test-table"

    with setup_and_reset_mssql_db(fixtures_for_setup=[(f"{source_table_name}.sql", None)]):
        job_input_parameters.update(
            {
                "full_load": False,
                "source_schema_name": random_schema,
                "source_table_name": source_table_name,
                "batch_size": batch_size,
            }
        )
        pipeline = load_pipeline(
            pipeline_path=f"{current_path}/fixtures/pipelines/{pipeline_config_fixture}",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )
        for k, v in job_input_parameters.items():
            pipeline.pipeline_config["jobs"][extract_job_name]["params"]["input"][k] = v

    # add an entry in a catalogue, like there was a previous run, ie baku would start current extraction
    # starting from the last fetch_end point when full_load is False
    source_metadata = {
        "catalog_type": "RDBMS",
        "schema_name": random_schema,
        "table_name": source_table_name,
        "fetch_start": str(prev_fetch_start),
        "fetch_end": str(prev_fetch_end),
        "fetch_type": job_input_parameters["fetch_column_type"],
        "num_records": 30,
        "metadata": {"db_type": "MSSQL"},
        "source_latency": str(prev_latency),
    }
    baku_catalog.job_name = extract_job_name
    baku_catalog.pipeline_name = pipeline.name
    baku_catalog.write_catalog_entry_partitioned_output(
        source_metadata=source_metadata,
        destination_type="S3",
        destination_metadata=[],
        check_pipeline_lock=False,
    )

    # validate pipeline status
    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result['state']}"

    extracted_files = baku_catalog.get_s3_files_to_process(
        source_pipeline_name="Baku_Local_Test_MSSQL_Extract",
        source_job_name=["extract-mssql-test-table"],
        max_files_per_batch=20,
    )
    assert extracted_files == []


@pytest.mark.parametrize(
    "source_table_name, job_input_parameters",
    # we only need source_table_name, job_input_parameters in this test
    [(v[0], v[1]) for v in default_fetch_start_is_high],
)
def test_with_full_load_false_and_empty_catalogue(
    source_table_name: str,
    job_input_parameters: dict[str, Any],
    baku_s3,
    config,
    logger: logging.Logger,
    baku_catalog: CatalogHandler,
    setup_and_reset_mssql_db: Callable,
    random_schema: str,
    tmp_path: pathlib.Path,
    reset_baku_db: Callable,
    batch_size: int = 11,
):
    """
    Test that checks full_load=False extract from MSSQL source database.
    We have no entries from the previous runs in the catalogue, and we pass the default_fetch_start high enough,
    thus we expect no data being extracted.
    """
    current_path = pathlib.Path(__file__).parent
    pipeline_config_fixture: str = "test_mssql_extract.yaml"
    extract_job_name = "extract-mssql-test-table"

    with setup_and_reset_mssql_db(fixtures_for_setup=[(f"{source_table_name}.sql", None)]):
        job_input_parameters.update(
            {
                "full_load": False,
                "source_schema_name": random_schema,
                "source_table_name": source_table_name,
                "batch_size": batch_size,
            }
        )
        pipeline = load_pipeline(
            pipeline_path=f"{current_path}/fixtures/pipelines/{pipeline_config_fixture}",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )
        for k, v in job_input_parameters.items():
            pipeline.pipeline_config["jobs"][extract_job_name]["params"]["input"][k] = v

    # validate pipeline status
    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result['state']}"

    extracted_files = baku_catalog.get_s3_files_to_process(
        source_pipeline_name="Baku_Local_Test_MSSQL_Extract",
        source_job_name=["extract-mssql-test-table"],
        max_files_per_batch=20,
    )
    assert extracted_files == []


@pytest.mark.parametrize(
    "source_table_name, job_input_parameters, prev_fetch_start, prev_fetch_end, prev_latency",
    prev_fetch_end_is_high + default_fetch_start_is_high,
)
def test_extract_rows_from_mssql_with_full_load_true(
    source_table_name: str,
    job_input_parameters: dict[str, Any],
    prev_fetch_start: int | dt.datetime,
    prev_fetch_end: int | dt.datetime,
    prev_latency: dt.datetime | None,
    baku_s3,
    config,
    logger: logging.Logger,
    baku_catalog: CatalogHandler,
    setup_and_reset_mssql_db: Callable,
    random_schema: str,
    tmp_path: pathlib.Path,
    reset_baku_db: Callable,
    batch_size: int = 11,
):
    """
    Test that checks full_load extract from MSSQL source database.
    In the setup phase we insert a metadata in the catalogue, that emulates previous run, which must be ignored
    by the next run with full_load=True.
    """
    current_path = pathlib.Path(__file__).parent
    pipeline_config_fixture: str = "test_mssql_extract.yaml"
    expected_rows: list[dict[str, Any]] = json.loads(load_fixture(f"fixtures/expectations/{source_table_name}.json"))
    n_rows = len(expected_rows)
    extract_job_name = "extract-mssql-test-table"
    fetch_column_name = "UPDATED_ETL"

    with setup_and_reset_mssql_db(fixtures_for_setup=[(f"{source_table_name}.sql", None)]):
        job_input_parameters.update(
            {
                "full_load": True,
                "source_schema_name": random_schema,
                "source_table_name": source_table_name,
                "batch_size": batch_size,
            }
        )
        pipeline = load_pipeline(
            pipeline_path=f"{current_path}/fixtures/pipelines/{pipeline_config_fixture}",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )
        for k, v in job_input_parameters.items():
            pipeline.pipeline_config["jobs"][extract_job_name]["params"]["input"][k] = v

    # add an entry in a catalogue, like there was a previous run, ie baku would start current extraction
    # starting from the last fetch_end point if full_load = False
    source_metadata = {
        "catalog_type": "RDBMS",
        "schema_name": random_schema,
        "table_name": source_table_name,
        "fetch_start": str(prev_fetch_start),
        "fetch_end": str(prev_fetch_end),
        "fetch_type": job_input_parameters["fetch_column_type"],
        "num_records": 30,
        "metadata": {"db_type": "MSSQL"},
        "source_latency": str(prev_latency),
    }
    baku_catalog.job_name = extract_job_name
    baku_catalog.pipeline_name = pipeline.name
    baku_catalog.write_catalog_entry_partitioned_output(
        source_metadata=source_metadata,
        destination_type="S3",
        destination_metadata=[],
        check_pipeline_lock=False,
    )

    # validate pipeline status
    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result['state']}"

    extracted_files = baku_catalog.get_s3_files_to_process(
        source_pipeline_name="Baku_Local_Test_MSSQL_Extract",
        source_job_name=["extract-mssql-test-table"],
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

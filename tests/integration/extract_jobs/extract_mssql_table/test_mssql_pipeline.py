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
from baku.handlers.db import MSSQLHandler
from baku.jobs import ExtractMSSQLTableJob
from baku.pipeline import load_pipeline
from baku.state import SUCCESS
from tests.integration.conftest import load_fixture, read_rows


@pytest.mark.parametrize(
    "source_table_name, job_input_parameters",
    [
        ################################################################################################################
        # fetch_column type is time related
        ################################################################################################################
        # in config fetch_column_type: smalldatetime
        (
            "events_smalldatetime",
            {
                "fetch_column_type": "smalldatetime",
                "source_latency_interval_seconds": 1,
                "default_fetch_start": "'2010-01-01 00:00:00.123'",
            },
        ),
        # in config fetch_column_type: datetime
        (
            "events_datetime",
            {
                "fetch_column_type": "datetime",
                "source_latency_interval_seconds": 1,
                "default_fetch_start": "'2010-01-01 00:00:00.123'",
            },
        ),
        # in config fetch_column_type: datetime2
        (
            "events_datetime2",
            {
                "fetch_column_type": "datetime2",
                "source_latency_interval_seconds": 1,
                "default_fetch_start": "'2010-01-01 00:00:00.12345'",
            },
        ),
        # in config fetch_column_type: int, integer in source table ddl, epoch sec
        (
            "events_integer_epoch_sec",
            {
                "fetch_column_type": "int",
                "source_latency_interval_seconds": 1,
                "default_fetch_start": 1262304000,
            },
        ),
        # in config fetch_column_type: int, bigint in source table ddl, epoch ms
        (
            "events_bigint_epoch_ms",
            {
                "fetch_column_type": "int",
                "source_latency_interval_seconds": 1,
                "default_fetch_start": 1262304000000,
            },
        ),
        ################################################################################################################
        # fetch_column type is incremental integer
        ################################################################################################################
        # in config fetch_column_type: int, integer in source table ddl, simple incremental
        (
            "events_integer_incremental",
            {"fetch_column_type": "int", "source_latency_interval_seconds": None, "default_fetch_start": 0},
        ),
        # in config fetch_column_type: int, bigint in source table ddl, simple incremental
        (
            "events_bigint_incremental",
            {
                "fetch_column_type": "int",
                "source_latency_interval_seconds": None,
                "default_fetch_start": 0,
            },
        ),
    ],
)
def test_extract_rows_from_mssql_with_various_fetch_column_types(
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
    Test that the job can fetch data from a MSSQL source database. Tests check various cases defined by parameters,
    including the cases with timestamp/datetime fetch column or integer fetch column.
    Additionally, we check that the extraction works on different size of input table and with different batch sizes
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
        for k, v in job_input_parameters.items():
            pipeline.pipeline_config["jobs"]["extract-mssql-test-table"]["params"]["input"][k] = v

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


@pytest.mark.parametrize(
    "fetch_column_type, source_latency_interval_seconds, expected_type",
    # fmt: off
    [
        # when the fetch_column is a date related type
        # smalldatetime
        ("smalldatetime", 0, dt.datetime),
        ("smalldatetime", 1, dt.datetime),
        ("smalldatetime", 10, dt.datetime),
        ("smalldatetime", None, dt.datetime),
        # datetime
        ("datetime", 0, dt.datetime),
        ("datetime", 1, dt.datetime),
        ("datetime", 10, dt.datetime),
        ("datetime", None, dt.datetime),
        # datetime2
        ("datetime2", 0, dt.datetime),
        ("datetime2", 1, dt.datetime),
        ("datetime2", 10, dt.datetime),
        ("datetime2", None, dt.datetime),
        # when fetch column is integer
        ("int", 1, int),         # unix epoch
        ("int", 10, int),        # unix epoch
        ("int", 0, None),        # either unix epoch or incremental
        ("int", None, None),     # pure integer incremental column
    ],
    # fmt: on
)
def test_calculate_source_latency_method(
    fetch_column_type: str,
    source_latency_interval_seconds: int,
    expected_type: type[dt.datetime | int | None],
    logger: logging.Logger,
    mssql_handler: MSSQLHandler,
    sql_server_current_time: dt.datetime,
    time_buffer_minutes: int = 20,
):
    """
    Test the _calculate_source_latency method of ExtractMSSQLTableJob
    """
    with patch.object(ExtractMSSQLTableJob, "__init__", return_value=None):
        job = ExtractMSSQLTableJob()
        job.source_latency_interval_seconds = source_latency_interval_seconds
        job.source_handler = mssql_handler
        job.fetch_column_type = fetch_column_type

        source_latency = job._calculate_source_latency()
        if not source_latency_interval_seconds and fetch_column_type.lower() == "int":
            # fetch_column is incremental integer or unix epoch
            assert source_latency is None
        else:
            lower_bound = sql_server_current_time - dt.timedelta(minutes=time_buffer_minutes)
            upper_bound = sql_server_current_time + dt.timedelta(minutes=time_buffer_minutes)

            assert isinstance(source_latency, expected_type)
            if "int" in fetch_column_type.lower():
                # fetch_column is a unix epoch
                source_latency_dt = dt.datetime.fromtimestamp(source_latency)
                assert lower_bound < source_latency_dt < upper_bound
            else:
                # fetch column is a datetime related field
                assert lower_bound < source_latency < upper_bound

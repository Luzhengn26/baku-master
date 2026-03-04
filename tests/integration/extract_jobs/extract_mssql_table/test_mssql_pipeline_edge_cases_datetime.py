# Python Standard Library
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


@pytest.mark.parametrize(
    "source_table_name, job_input_parameters",
    [
        (
            "events_edge_case_datetime",
            {
                "fetch_column_type": "datetime",
                "source_latency_interval_seconds": 60,
                "default_fetch_start": "'2010-01-01 00:00:00.12345'",
            },
        ),
    ],
)
def test_extract_rows_from_mssql_edge_case_with_datetime_positive_scenario(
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
    Check that with native MSSQL date types the rounding issue (DWH-4648) does not happen anymore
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

        catalog_insert_query = f"""
        insert into baku_catalog.rdbms_catalog (
            id,
            pipeline_name,
            pipeline_id,
            job_name,
            job_id,
            schema_name,
            table_name,
            fetch_start,
            fetch_end,
            fetch_type,
            num_records,
            metadata,
            created,
            updated,
            source_latency,
            fetch_end_audit_log_migration
        ) values  (
            '17746383',
            '{pipeline_name}',
            '9f0350ea-2208-4fbd-b919-bf8bdf7b0e14',
            'extract-mssql-test-table',
            'b04f8838-25e8-4c5f-9abf-392bd702239c',
            '{random_schema}',
            '{source_table_name}',
            '2023-11-30 14:32:35.530001',
            '2024-04-16 08:45:43.340001',
            'timestamp',
            1,
            '123',
            '2024-04-16 08:51:12.589640 +00:00',
            '2024-04-16 08:51:12.589640 +00:00',
            '2024-04-16 08:50:11.750000',
            Null
        );
        """
        baku_db.execute(catalog_insert_query)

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

# Python Standard Library
import pathlib

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import state
from baku.pipeline import load_pipeline


@pytest.mark.parametrize(
    "test_set",
    [
        # Test case - successfully finished. Counts in the dest table and on the source are equal
        {
            "data_quality_checks": {"source_count_check": {"on_failure": "fail"}},
            "expected_dq_is_pass": True,
            "expected_piepline_state": state.SUCCESS,
            "fixture_catalog_mapping": [
                {
                    "source": {
                        "catalog_type": "RDBMS",
                        "schema_name": "test",
                        "table_name": "test_table",
                        "fetch_start": "2020-02-13 16:50:25.611893",
                        "fetch_end": "2020-02-18 17:50:25.611893",
                        "fetch_type": "timestamp",
                        "num_records": 3,
                        "metadata": {"db_type": "PostgreSQL"},
                        "source_latency": "100",
                    },
                    "destination": {
                        "catalog_type": "S3",
                        "bucket": "n26-etl-local",
                        "file_path": "baku/local_test/generated_data.csv",
                        "data_level": "level_3",
                        "batch_id": "97cfd4f1-f1d6-45cb-b98c-c1a60ae74fe4",
                        "metadata": {"num_records": 3},
                    },
                },
                {
                    "source": {
                        "catalog_type": "RDBMS",
                        "schema_name": "test",
                        "table_name": "test_table",
                        "fetch_start": "2020-02-18 17:50:25.611893",
                        "fetch_end": "2020-02-18 18:50:25.611893",
                        "fetch_type": "timestamp",
                        "num_records": 2,
                        "metadata": {"db_type": "PostgreSQL"},
                        "source_latency": "100",
                    },
                    "destination": {
                        "catalog_type": "S3",
                        "bucket": "n26-etl-local",
                        "file_path": "baku/local_test/generated_data_with_update.csv",
                        "data_level": "level_3",
                        "batch_id": "ce8d9542-ff77-41ec-8e2e-3608bfda9432",
                        "metadata": {"num_records": 2},
                    },
                },
            ],
        },
        # Test case - fail. Counts in the dest table and on the source are not equal
        {
            "data_quality_checks": {"source_count_check": {"on_failure": "fail"}},
            "expected_dq_is_pass": False,
            "expected_piepline_state": state.FAILED,
            "fixture_catalog_mapping": [
                {
                    "source": {
                        "catalog_type": "RDBMS",
                        "schema_name": "test",
                        "table_name": "test_table",
                        "fetch_start": "2020-02-18 17:50:25.611893",
                        "fetch_end": "2020-02-18 18:50:25.611893",
                        "fetch_type": "timestamp",
                        "num_records": 10,  # only 2 records in file
                        "metadata": {"db_type": "PostgreSQL"},
                        "source_latency": "100",
                    },
                    "destination": {
                        "catalog_type": "S3",
                        "bucket": "n26-etl-local",
                        "file_path": "baku/local_test/generated_data_with_update.csv",
                        "data_level": "level_3",
                        "batch_id": "ce8d9542-ff77-41ec-8e2e-3608bfda9432",
                        "metadata": {"num_records": 10},  # only 2 records in file
                    },
                },
            ],
        },
        # Test case - fail with warning. Count check is not passed but tests pass because of warning on failure setting
        {
            "data_quality_checks": {"source_count_check": {"on_failure": "warning"}},
            "expected_dq_is_pass": False,
            "expected_piepline_state": state.SUCCESS,
            "fixture_catalog_mapping": [
                {
                    "source": {
                        "catalog_type": "RDBMS",
                        "schema_name": "test",
                        "table_name": "test_table",
                        "fetch_start": "2023-02-18 17:50:25.611893",
                        "fetch_end": "2023-02-18 18:50:25.611893",
                        "fetch_type": "timestamp",
                        "num_records": 50,  # only 2 records in file
                        "metadata": {"db_type": "PostgreSQL"},
                        "source_latency": "100",
                    },
                    "destination": {
                        "catalog_type": "S3",
                        "bucket": "n26-etl-local",
                        "file_path": "baku/local_test/generated_data_with_update.csv",
                        "data_level": "level_3",
                        "batch_id": "ce8d9542-ff77-41ec-8e2e-3608bfda9432",
                        "metadata": {"num_records": 50},  # only 2 records in file
                    },
                },
            ],
        },
        # Test case - DQ is not defined. So pipeline should finish successfully even with incorrect data
        {
            "data_quality_checks": None,
            "expected_piepline_state": state.SUCCESS,
            "fixture_catalog_mapping": [
                {
                    "source": {
                        "catalog_type": "RDBMS",
                        "schema_name": "test",
                        "table_name": "test_table",
                        "fetch_start": "2023-02-18 17:50:25.611893",
                        "fetch_end": "2023-02-18 18:50:25.611893",
                        "fetch_type": "timestamp",
                        "num_records": 13,  # wrong, only 2 records in file. But DQ is disabled
                        "metadata": {"db_type": "PostgreSQL"},
                        "source_latency": "100",
                    },
                    "destination": {
                        "catalog_type": "S3",
                        "bucket": "n26-etl-local",
                        "file_path": "baku/local_test/generated_data_with_update.csv",
                        "data_level": "level_3",
                        "batch_id": "ce8d9542-ff77-41ec-8e2e-3608bfda9432",
                        "metadata": {"num_records": 13},  # wrong, only 2 records in file. But DQ is disabled
                    },
                },
            ],
        },
    ],
)
def test_dq_count_check(
    test_set,
    reset_baku_db,
    config,
    logger,
    setup_and_reset_db,
    setup_and_reset_localstack,
    redshift_dwh,
    baku_db,
    baku_catalog,
    baku_s3,
):
    # Reproduce Extract phase results in catalog tables
    for mapping_entry in test_set["fixture_catalog_mapping"]:
        baku_catalog.write_catalog_entry(
            source_metadata=mapping_entry["source"],
            source_ids=None,
            destination_metadata=mapping_entry["destination"],
            check_pipeline_lock=False,
        )

    # Run a test pipeline in the test env
    with setup_and_reset_localstack(handler=baku_s3):
        with setup_and_reset_db(redshift_dwh, schema="public"):
            current_dir = pathlib.Path(__file__).parent
            pipeline = load_pipeline(
                pipeline_path=current_dir / "transform_import_pipeline.yaml",
                pipeline_parameters={},
                config=config,
                logger=logger,
            )

            pipeline.pipeline_config["jobs"]["import-to-postgres"]["params"]["data_quality_checks"] = test_set[
                "data_quality_checks"
            ]
            pipeline_result = pipeline.run()
            assert (
                pipeline_result["state"] == test_set["expected_piepline_state"]
            ), f"Unexpected pipeline result: {pipeline_result['state']}"

            # Check a new entry in the dq catalog
            if test_set["data_quality_checks"] is not None:
                assert (
                    next(
                        baku_db.execute(
                            f"""
                    select count(1) from baku_catalog.data_quality_checks_log
                    where is_passed = {test_set['expected_dq_is_pass']};
                    """
                        )
                    )[0][0]
                    == 1
                )

            else:
                # dq checks is disabled so no records added to the catalog
                assert next(baku_db.execute("select count(1) from baku_catalog.data_quality_checks_log;"))[0][0] == 0

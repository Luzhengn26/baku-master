# Python Standard Library
import csv
import datetime
import io
import pathlib

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import state
from baku.pipeline import load_pipeline
from tests.integration.conftest import assert_table, load_fixture


@pytest.mark.parametrize(
    "fixture_catalog_mapping",
    [
        {
            "source": {
                "catalog_type": "S3",
                "bucket": "n26-etl-local",
                "file_path": "fake-source/local_test/generated_data.csv",
                "data_level": "level_3",
                "batch_id": "97cfd4f1-f1d6-45cb-b98c-c1a60ae74fe4",
                "metadata": {},
            },
            "destination": {
                "catalog_type": "S3",
                "bucket": "n26-etl-local",
                "file_path": "local_test/generated_data.csv",
                "data_level": "level_3",
                "batch_id": "97cfd4f1-f1d6-45cb-b98c-c1a60ae74fe4",
                "metadata": {},
            },
        }
    ],
)
def test_copy_file_to_postgresql_job_with_apend(
    fixture_catalog_mapping,
    reset_baku_db,
    config,
    logger,
    setup_and_reset_db,
    setup_and_reset_localstack,
    baku_db,
    aurora_odp,
    baku_catalog,
    baku_s3,
):
    """This tests the entire PostgreSQLJob from a test pipeline using predefined fixtures"""
    csv_content = load_fixture("fixtures/localstack/baku/local_test/generated_data.csv")
    reader = csv.DictReader(io.StringIO(csv_content), delimiter="\t")

    baku_catalog.write_catalog_entry(
        source_metadata=fixture_catalog_mapping["source"],
        source_ids=None,
        destination_metadata=fixture_catalog_mapping["destination"],
        check_pipeline_lock=False,
    )

    with setup_and_reset_localstack(handler=baku_s3):
        with setup_and_reset_db(aurora_odp, schema="public"):
            current_dir = pathlib.Path(__file__).parent
            pipeline = load_pipeline(
                pipeline_path=current_dir / "import_pipeline.yaml",
                pipeline_parameters={},
                config=config,
                logger=logger,
            )
            pipeline_result = pipeline.run()
            assert pipeline_result["state"] == state.SUCCESS, f"Unexpected pipeline result: {pipeline_result['state']}"
            assert_table(
                db=aurora_odp,
                expected=list(reader),
                table="public.copy_table_append",
                columns=["id", "field_1", "field_2", "updated", "etl_batch_id"],
            )

            # fmt: off
            assert (list(baku_db.execute(f"""
                SELECT
                    pipeline_name,
                    job_name,
                    destination_table,
                    copy_status,
                    num_records_copied
                FROM baku_catalog.postgresql_copy_catalog
                WHERE pipeline_name = '{pipeline.name}';
            """)) == [[
                ("Test_PostgreSQL_Copy", "import-to-postgres", "public.copy_table_append", "CONFIRMED", 3)
            ]])
            # fmt: on


@pytest.mark.parametrize(
    "fixture_catalog_mapping",
    [
        [
            {
                "source": {
                    "catalog_type": "S3",
                    "bucket": "n26-etl-local",
                    "file_path": "fake-source/local_test/generated_data.csv",
                    "data_level": "level_3",
                    "batch_id": "97cfd4f1-f1d6-45cb-b98c-c1a60ae74fe4",
                    "metadata": {},
                },
                "destination": {
                    "catalog_type": "S3",
                    "bucket": "n26-etl-local",
                    "file_path": "local_test/generated_data.csv",
                    "data_level": "level_3",
                    "batch_id": "97cfd4f1-f1d6-45cb-b98c-c1a60ae74fe4",
                    "metadata": {"num_records": 3},
                },
            },
            {
                "source": {
                    "catalog_type": "S3",
                    "bucket": "n26-etl-local",
                    "file_path": "fake-source/local_test/generated_data_with_update.csv",
                    "data_level": "level_3",
                    "batch_id": "ce8d9542-ff77-41ec-8e2e-3608bfda9432",
                    "metadata": {},
                },
                "destination": {
                    "catalog_type": "S3",
                    "bucket": "n26-etl-local",
                    "file_path": "local_test/generated_data_with_update.csv",
                    "data_level": "level_3",
                    "batch_id": "ce8d9542-ff77-41ec-8e2e-3608bfda9432",
                    "metadata": {"num_records": 2},
                },
            },
        ]
    ],
)
def test_copy_multiple_files_to_postgresql_with_append(
    fixture_catalog_mapping,
    reset_baku_db,
    config,
    logger,
    setup_and_reset_db,
    setup_and_reset_localstack,
    baku_db,
    aurora_odp,
    baku_catalog,
    baku_s3,
):
    for mapping_entry in fixture_catalog_mapping:
        baku_catalog.write_catalog_entry(
            source_metadata=mapping_entry["source"],
            source_ids=None,
            destination_metadata=mapping_entry["destination"],
            check_pipeline_lock=False,
        )

    with setup_and_reset_localstack(handler=baku_s3):
        with setup_and_reset_db(aurora_odp, schema="public"):
            current_dir = pathlib.Path(__file__).parent
            pipeline = load_pipeline(
                pipeline_path=current_dir / "import_pipeline.yaml",
                pipeline_parameters={},
                config=config,
                logger=logger,
            )
            pipeline_result = pipeline.run()
            assert pipeline_result["state"] == state.SUCCESS, f"Unexpected pipeline result: {pipeline_result['state']}"

            assert list(aurora_odp.execute("SELECT * FROM public.copy_table_append ORDER BY id;")) == [
                [
                    (
                        1,
                        'contains a double quote "a',
                        '{"a": 1}',
                        datetime.datetime(2023, 4, 12, 11, 43, 14, 70505),
                        "97cfd4f1-f1d6-45cb-b98c-c1a60ae74fe4",
                    ),
                    (
                        2,
                        "does not contain any quote",
                        '{"a": 1}',
                        datetime.datetime(2023, 4, 12, 11, 43, 14, 70505),
                        "97cfd4f1-f1d6-45cb-b98c-c1a60ae74fe4",
                    ),
                    (
                        2,
                        "does not contain any quote",
                        '{"a": 2}',
                        datetime.datetime(2023, 4, 12, 11, 44, 14, 70505),
                        "ce8d9542-ff77-41ec-8e2e-3608bfda9432",
                    ),
                    (
                        2,
                        "does not contain any quote",
                        '{"a": 3}',
                        datetime.datetime(2023, 4, 12, 11, 45, 14, 70505),
                        "ce8d9542-ff77-41ec-8e2e-3608bfda9432",
                    ),
                    (
                        3,
                        None,
                        '{"a": 1, "b": null}',
                        datetime.datetime(2023, 4, 12, 11, 43, 14, 70505),
                        "97cfd4f1-f1d6-45cb-b98c-c1a60ae74fe4",
                    ),
                ],
            ]

            # fmt: off
            assert (list(baku_db.execute(f"""
                SELECT
                    pipeline_name,
                    job_name,
                    destination_table,
                    copy_status,
                    num_records_copied
                FROM baku_catalog.postgresql_copy_catalog
                WHERE pipeline_name = '{pipeline.name}'
                ORDER BY created;
            """)) == [[
                ("Test_PostgreSQL_Copy", "import-to-postgres", "public.copy_table_append", "CONFIRMED", 5),
                ("Test_PostgreSQL_Copy", "import-to-postgres", "public.copy_table_append", "CONFIRMED", 5),
            ]])
            # fmt: on

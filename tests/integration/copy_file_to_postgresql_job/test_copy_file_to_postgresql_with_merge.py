# Python Standard Library
import datetime
import pathlib

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import state
from baku.pipeline import load_pipeline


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
                    "metadata": {},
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
                    "metadata": {},
                },
            },
        ]
    ],
)
def test_copy_file_to_postgresql_with_merge_single(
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
    """
    This test loads 2 files into a table in Postgresql.
    The second file contains an update for a row in the first file.
    The results should match the latest state of each row, without duplications.

    The test runs the same pipeline twice because the job is currently limited to process 1 file at a time.
    @see: CopyFileToPostgresqlJob.MAX_FILES_PER_BATCH = 1
    """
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
            pipeline.pipeline_config["jobs"]["import-to-postgres"]["params"]["table_name"] = "copy_table_merge"
            pipeline.pipeline_config["jobs"]["import-to-postgres"]["params"]["write_mode"] = "merge"
            pipeline.pipeline_config["jobs"]["import-to-postgres"]["params"]["sort_column"] = "updated"
            pipeline.pipeline_config["jobs"]["import-to-postgres"]["params"]["max_files_per_batch"] = 1
            pipeline_result = pipeline.run()
            assert pipeline_result["state"] == state.SUCCESS, f"Unexpected pipeline result: {pipeline_result['state']}"

            pipeline = load_pipeline(
                pipeline_path=current_dir / "import_pipeline.yaml",
                pipeline_parameters={},
                config=config,
                logger=logger,
            )
            pipeline.pipeline_config["jobs"]["import-to-postgres"]["params"]["table_name"] = "copy_table_merge"
            pipeline.pipeline_config["jobs"]["import-to-postgres"]["params"]["write_mode"] = "merge"
            pipeline.pipeline_config["jobs"]["import-to-postgres"]["params"]["sort_column"] = "updated"
            pipeline.pipeline_config["jobs"]["import-to-postgres"]["params"]["max_files_per_batch"] = 1
            pipeline_result = pipeline.run()
            assert pipeline_result["state"] == state.SUCCESS, f"Unexpected pipeline result: {pipeline_result['state']}"

            assert list(aurora_odp.execute("SELECT * FROM public.copy_table_merge ORDER BY id;")) == [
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
                ("Test_PostgreSQL_Copy", "import-to-postgres", "public.copy_table_merge", "CONFIRMED", 3),
                ("Test_PostgreSQL_Copy", "import-to-postgres", "public.copy_table_merge", "CONFIRMED", 2),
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
                    "metadata": {},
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
                    "metadata": {},
                },
            },
        ]
    ],
)
def test_copy_multiple_file_to_postgresql_with_merge(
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
    """
    This test loads 2 files into a table in Postgresql.
    The second file contains an update for a row in the first file.
    The results should match the latest state of each row, without duplications.

    The test runs the same pipeline twice because the job is currently limited to process 1 file at a time.
    @see: CopyFileToPostgresqlJob.MAX_FILES_PER_BATCH = 1
    """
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
            pipeline.pipeline_config["jobs"]["import-to-postgres"]["params"]["table_name"] = "copy_table_merge"
            pipeline.pipeline_config["jobs"]["import-to-postgres"]["params"]["write_mode"] = "merge"
            pipeline.pipeline_config["jobs"]["import-to-postgres"]["params"]["sort_column"] = "updated"
            pipeline_result = pipeline.run()
            assert pipeline_result["state"] == state.SUCCESS, f"Unexpected pipeline result: {pipeline_result['state']}"

            assert list(aurora_odp.execute("SELECT * FROM public.copy_table_merge ORDER BY id;")) == [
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
                ("Test_PostgreSQL_Copy", "import-to-postgres", "public.copy_table_merge", "CONFIRMED", 5),
            ]])
            # fmt: on

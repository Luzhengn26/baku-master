# Python Standard Library
import pathlib

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import state
from baku.pipeline import load_pipeline
from tests.integration.conftest import assert_table


@pytest.mark.parametrize(
    "fixture_catalog_mapping",
    [
        [
            {
                "source": {
                    "catalog_type": "S3",
                    "bucket": "n26-etl-local",
                    "file_path": "fake-source/local_test/invalid_data.csv",
                    "data_level": "level_3",
                    "batch_id": "97cfd4f1-f1d6-45cb-b98c-c1a60ae74fe4",
                    "metadata": {},
                },
                "destination": {
                    "catalog_type": "S3",
                    "bucket": "n26-etl-local",
                    "file_path": "local_test/invalid_data.csv",
                    "data_level": "level_3",
                    "batch_id": "97cfd4f1-f1d6-45cb-b98c-c1a60ae74fe4",
                    "metadata": {},
                },
            },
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
        ]
    ],
)
def test_copy_invalid_file_to_postgresql_job_with_append(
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
    """This tests the entire PostgreSQLJob from a test pipeline using predefined fixtures

    When processing an invalid file, we should see UNCONFIRMED entries in the catalog and no rows in the table.
    The pipeline should also retry the same invalid file and not continue with the next one.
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

            # When running multiple times, we should see the same results meaning that
            # the invalid file is being processed everytime.
            for _ in range(2):
                pipeline = load_pipeline(
                    pipeline_path=current_dir / "import_pipeline.yaml",
                    pipeline_parameters={},
                    config=config,
                    logger=logger,
                )
                pipeline_result = pipeline.run()
                assert (
                    pipeline_result["state"] == state.FAILED
                ), f"Unexpected pipeline result: {pipeline_result['state']}"
                assert_table(
                    db=aurora_odp,
                    expected=[],
                    table="public.copy_table_append",
                    columns=["id", "field_1", "field_2", "updated", "etl_batch_id"],
                )

                assert (
                    list(
                        baku_db.execute(
                            f"""
                                SELECT
                                    pipeline_name,
                                    job_name,
                                    destination_table,
                                    copy_status,
                                    num_records_copied
                                FROM baku_catalog.postgresql_copy_catalog
                                WHERE pipeline_name = '{pipeline.name}';
                            """
                        )
                    )
                    == [
                        [
                            (
                                "Test_PostgreSQL_Copy",
                                "import-to-postgres",
                                "public.copy_table_append",
                                "UNCONFIRMED",
                                0,
                            )
                        ]
                    ]
                )

# Python Standard Library
import itertools
import pathlib
import uuid

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.catalog.catalog_handler import CatalogHandler
from baku.handlers.db import RDBHandlerInterface
from baku.jobs import CopyFileToPostgresqlJob
from baku.pipeline import load_pipeline


def fetch_db_data(q: str, db: RDBHandlerInterface):
    return list(itertools.chain.from_iterable(db.execute(q)))


@pytest.mark.parametrize(
    "fixture_catalog_mapping",
    [
        {
            "source": {
                "catalog_type": "S3",
                "bucket": "n36-etl-local",
                "file_path": "fake-source/local_test/generated_data.csv",
                "data_level": "level_3",
                "batch_id": "97cfd4f1-f1d6-45cb-b98c-c1a60ae74fe4",
                "metadata": {},
            },
            "destination": {
                "catalog_type": "S3",
                "bucket": "n36-etl-local",
                "file_path": "local_test/generated_data.csv",
                "data_level": "level_3",
                "batch_id": "97cfd4f1-f1d6-45cb-b98c-c1a60ae74fe4",
                "metadata": {},
            },
        }
    ],
)
def test_postgresql_copy_confirmation(
    fixture_catalog_mapping,
    reset_baku_db,
    config,
    logger,
    baku_db,
    aurora_odp,
    baku_catalog,
    baku_s3,
    setup_and_reset_localstack,
    setup_and_reset_db,
):
    # Setup catalog entries
    # baku_catalog.pipeline_name = pipeline_name
    baku_catalog.write_catalog_entry(
        source_metadata=fixture_catalog_mapping["source"],
        source_ids=None,
        destination_metadata=fixture_catalog_mapping["destination"],
        check_pipeline_lock=False,
    )

    current_dir = pathlib.Path(__file__).parent
    pipeline = load_pipeline(
        pipeline_path=current_dir / "import_pipeline.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    job_name = "import-to-postgres"
    job_instance = CopyFileToPostgresqlJob(
        name=job_name,
        pipeline_id=pipeline.id,
        pipeline_name=pipeline.name,
        pipeline_lock_key=pipeline.lock_key,
        params=pipeline.pipeline_config["jobs"][job_name],
        env_config=pipeline.env_config,
        secrets_handler=pipeline.secrets_handler,
        metadata_handler=pipeline.metadata_handler,
        logger=logger,
        pipeline_base_directory=str(current_dir),
    )
    job_instance._parse_input()

    # we need a handler initialised with above job's attributes for lock checking to work
    job_catalog_handler = CatalogHandler(
        env_config=config.env_config,
        db_handler=baku_db,
        pipeline_name=pipeline.name,
        pipeline_id=pipeline.id,
        pipeline_lock_key=pipeline.lock_key,
        job_name=job_name,
        job_id=str(uuid.uuid4()),
    )

    with setup_and_reset_localstack(handler=baku_s3):
        with setup_and_reset_db(aurora_odp, schema="public"):
            # we need to get the current source_ids to for the dummy catalog mapping below
            # this has been created by the register_csv_in_catalog fixture
            catalog_query = (
                "SELECT source_id "
                "FROM baku_catalog.catalog_mapping "
                f"WHERE pipeline_name = '{baku_catalog.pipeline_name}'"
                f"AND job_name = '{baku_catalog.job_name}' "
            )
            target_source_ids_r = fetch_db_data(catalog_query, baku_db)
            target_source_ids = [x[0] for x in target_source_ids_r]

            # Write some entries to the catalog as would be done in the copy job
            # By default these are unconfirmed copies
            destination_metadata = {
                "catalog_type": "Postgresql_Copy",
                "db_config_name": job_instance.destination_name,
                "destination_db_name": "test_db",
                "destination_table": job_instance.destination_table,
            }

            source_metadata = {"catalog_type": "S3"}

            job_catalog_handler.write_catalog_entry(
                source_metadata=source_metadata,
                source_ids=target_source_ids,
                destination_metadata=destination_metadata,
                check_pipeline_lock=False,
            )

            catalog_test_query = (
                f"SELECT COUNT(*) "
                f"FROM baku_catalog.postgresql_copy_catalog "
                f"WHERE pipeline_name = '{job_catalog_handler.pipeline_name}' "
                f"AND copy_status = 'UNCONFIRMED'"
            )
            # catalog_count_result = list(itertools.chain.from_iterable(baku_db.execute(catalog_test_query)))
            catalog_count_result_before = fetch_db_data(catalog_test_query, baku_db)
            # there should be one UNCONFIRMED COPY record in postgresql_copy_catalog
            assert catalog_count_result_before[0][0] == 1

            # Write the dummy data to the table
            aurora_odp.copy_from(
                file_path="local_test/generated_data.csv",
                dest_table="public.copy_table_append",
                columns=tuple(["id", "field_1", "field_2", "updated", "etl_batch_id"]),
                sep="\t",
                format="CSV",
                quote='"',
                null="\\N",
                header=True,
                encoding="utf-8",
                autocommit=True,
                open_fn=baku_s3.open,
            )

            # check count that our test is correctly configured
            end_table_query = """
                SELECT COUNT(*)
                FROM public.copy_table_append
                WHERE etl_batch_id = '97cfd4f1-f1d6-45cb-b98c-c1a60ae74fe4';
            """
            end_table_count_before = fetch_db_data(end_table_query, aurora_odp)
            assert end_table_count_before[0][0] == 3, "failed for batch_id: 97cfd4f1-f1d6-45cb-b98c-c1a60ae74fe4"

            # run the copy confirmation step
            job_instance._check_unconfirmed_copies(catalog_handler=job_catalog_handler, destination_db=aurora_odp)

            catalog_count_result_after = fetch_db_data(catalog_test_query, baku_db)
            # there should be 0 UNCONFIRMED COPY records in the postgresql_copy_catalog
            assert catalog_count_result_after[0][0] == 0

            # table should be cleaned up too
            end_table_count_after = fetch_db_data(end_table_query, aurora_odp)
            assert (
                end_table_count_after[0][0] == 0
            ), "failed to delete records for batch_id: 97cfd4f1-f1d6-45cb-b98c-c1a60ae74fe4"

# Python Standard Library
import csv
import io

# Baku Dependencies
from baku.handlers.storage import AWSS3Handler
from config import Config
from tests.integration.conftest import assert_table, load_fixture


def test_postgresql_handler_copy(
    reset_baku_db, config: Config, baku_s3: AWSS3Handler, aurora_odp, setup_and_reset_localstack, setup_and_reset_db
) -> None:
    """This tests only the COPY method from the PostgreSQLHandler"""
    csv_content = load_fixture("fixtures/localstack/baku/local_test/sample_data.csv")
    reader = csv.DictReader(io.StringIO(csv_content), delimiter="\t")
    pg_handler = config.secrets_handler.get_service("aurora_odp", config.env_config)

    with setup_and_reset_localstack(handler=baku_s3):
        with setup_and_reset_db(aurora_odp, schema="public"):
            pg_handler.copy_from(
                file_path="local_test/sample_data.csv",
                dest_table="public.copy_table",
                columns=tuple(["id", "field_1", "field_2", "etl_batch_id"]),
                sep="\t",
                format="CSV",
                quote='"',
                null="\\N",
                header=True,
                encoding="utf-8",
                autocommit=True,
                open_fn=baku_s3.open,
            )

            assert_table(
                db=pg_handler,
                expected=list(reader),
                table="public.copy_table",
                columns=["id", "field_1", "field_2", "etl_batch_id"],
            )

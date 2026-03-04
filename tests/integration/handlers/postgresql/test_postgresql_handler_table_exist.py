# Third Party Dependencies
import pytest

# Baku Dependencies
from config import Config


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "schema": "public",
            "table": "copy_table",
            "expected_result": True,
        },
        {
            "schema": "public",
            "table": "some_table",
            "expected_result": False,
        },
    ],
)
def test_postgresql_handler_table_exist(
    reset_baku_db, config: Config, aurora_odp, setup_and_reset_db, test_set
) -> None:
    """This tests checks if PostgreSQLHandler.table_exist() method works correctly."""
    pg_handler = config.secrets_handler.get_service("aurora_odp", config.env_config)
    with setup_and_reset_db(aurora_odp, schema="public"):
        assert pg_handler.table_exist(test_set["schema"], test_set["table"]) == test_set["expected_result"]

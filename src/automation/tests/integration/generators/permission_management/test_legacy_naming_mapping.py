# Python Standard Library
from collections.abc import Callable
from unittest import mock

# Baku Dependencies
from automation.generators.permissions_management import RequestedObject
from automation.logger import get_logger

automation_logger = get_logger("test")


def test_legacy_naming_mapping(
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: Callable,
):
    with setup_and_reset_db(fixtures_for_setup=["0015_xref_baku1_x_baku2_prefix.sql"]):
        with mock.patch("api.tasks.utils.get_redshift_credentials", return_value=fixtures_db_credentials):

            redshift_object = RequestedObject(requested_object="test_schema.test_object", logger=automation_logger)

            assert redshift_object.legacy_naming_mapping == [
                {"baku1_prefix": "ad", "baku2_prefix": "adamantium"},
                {"baku1_prefix": "ae", "baku2_prefix": "aether"},
                {"baku1_prefix": "ag", "baku2_prefix": "argentum"},
            ]

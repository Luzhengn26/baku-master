# Python Standard Library
from collections.abc import Callable
from pathlib import Path
from unittest import mock
from unittest.mock import PropertyMock

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.handlers.redshift import Redshift

positive_test_cases = {
    # positive scenarios
    # here we check if the method `get_non_trivial_group_permissions` provides expected behavior when the
    # group has permissions granted to them
    "positive scenario: group has multiple SELECT permissions on tables": (
        Path("0041_create_admin_schema_and_group_permissions_view.sql"),
        "test_group_with_permissions",
        2,  # Expected 2 objects with permissions (admin.group_test_table_1, admin.group_test_table_2)
    ),
    "positive scenario: group has mixed permissions on tables": (
        Path("0041_create_admin_schema_and_group_permissions_view.sql"),
        "test_group_mixed_permissions",
        1,  # Only 1 object with permissions on non-excluded schemas (admin.group_test_table_1)
    ),
}


@pytest.mark.parametrize(
    "source_file,group_name,expected_count", positive_test_cases.values(), ids=positive_test_cases.keys()
)
def test_get_non_trivial_group_permissions_positive_cases(
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: Callable,
    random_schema: str,
    source_file: Path,
    group_name: str,
    expected_count: int,
):
    with setup_and_reset_db(fixtures_for_setup=[source_file]):
        with mock.patch(
            "automation.handlers.redshift.Redshift._get_db_credentials",
            new_callable=PropertyMock,
            return_value=fixtures_db_credentials,
        ) as _:
            redshift_handler = Redshift()
            permission_count = redshift_handler.get_non_trivial_group_permissions(group_name)

            # Check that we got the expected count of objects with permissions
            assert permission_count == expected_count
            # Check that the count is greater than 0 for positive cases
            assert permission_count > 0


negative_test_cases = {
    # negative scenarios
    # here we check if the method `get_non_trivial_group_permissions` provides expected behavior when the
    # group has no permissions or the group doesn't exist
    "negative scenario: group exists but has no permissions": (
        Path("0041_create_admin_schema_and_group_permissions_view.sql"),
        "test_group_no_permissions",
        0,  # No permissions expected
    ),
    "negative scenario: group does not exist": (
        Path("0041_create_admin_schema_and_group_permissions_view.sql"),
        "nonexistent_group",
        0,  # No permissions expected
    ),
}


@pytest.mark.parametrize(
    "source_file,group_name,expected_count", negative_test_cases.values(), ids=negative_test_cases.keys()
)
def test_get_non_trivial_group_permissions_negative_cases(
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: Callable,
    random_schema: str,
    source_file: Path,
    group_name: str,
    expected_count: int,
):
    with setup_and_reset_db(fixtures_for_setup=[source_file]):
        with mock.patch(
            "automation.handlers.redshift.Redshift._get_db_credentials",
            new_callable=PropertyMock,
            return_value=fixtures_db_credentials,
        ) as _:
            redshift_handler = Redshift()
            permission_count = redshift_handler.get_non_trivial_group_permissions(group_name)

            # Check that we got no permissions (count = 0)
            assert permission_count == expected_count
            assert permission_count == 0

# Python Standard Library
from collections.abc import Callable
from pathlib import Path
from unittest import mock
from unittest.mock import PropertyMock

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.handlers.redshift import Redshift
from automation.handlers.redshift.redshift import IdentityType

positive_test_cases = {
    # positive scenarios - identities with non-trivial permissions
    "positive scenario: user has multiple SELECT permissions on tables": (
        Path("0040_create_admin_schema_and_user_permissions_view.sql"),
        "test_user_with_permissions",
        IdentityType.USER,
        True,
    ),
    "positive scenario: user has mixed permissions on tables": (
        Path("0040_create_admin_schema_and_user_permissions_view.sql"),
        "test_user_mixed_permissions",
        IdentityType.USER,
        True,
    ),
    "positive scenario: group has multiple SELECT permissions on tables": (
        Path("0041_create_admin_schema_and_group_permissions_view.sql"),
        "test_group_with_permissions",
        IdentityType.GROUP,
        True,
    ),
    "positive scenario: group has mixed permissions on tables": (
        Path("0041_create_admin_schema_and_group_permissions_view.sql"),
        "test_group_mixed_permissions",
        IdentityType.GROUP,
        True,
    ),
}


@pytest.mark.parametrize(
    "source_file,identity_name,identity_type,expected_result",
    positive_test_cases.values(),
    ids=positive_test_cases.keys(),
)
def test_identity_has_non_trivial_permissions_positive_cases(
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: Callable,
    random_schema: str,
    source_file: Path,
    identity_name: str,
    identity_type: IdentityType,
    expected_result: bool,
):
    with setup_and_reset_db(fixtures_for_setup=[source_file]):
        with mock.patch(
            "automation.handlers.redshift.Redshift._get_db_credentials",
            new_callable=PropertyMock,
            return_value=fixtures_db_credentials,
        ) as _:
            redshift_handler = Redshift()
            has_permissions = redshift_handler.identity_has_non_trivial_permissions(identity_name, identity_type)

            # Check that the identity has non-trivial permissions
            assert has_permissions == expected_result
            assert has_permissions is True


negative_test_cases = {
    # negative scenarios - identities without non-trivial permissions
    "negative scenario: user exists but has no permissions": (
        Path("0040_create_admin_schema_and_user_permissions_view.sql"),
        "test_user_no_permissions",
        IdentityType.USER,
        False,
    ),
    "negative scenario: user does not exist": (
        Path("0040_create_admin_schema_and_user_permissions_view.sql"),
        "nonexistent_user",
        IdentityType.USER,
        False,
    ),
    "negative scenario: group exists but has no permissions": (
        Path("0041_create_admin_schema_and_group_permissions_view.sql"),
        "test_group_no_permissions",
        IdentityType.GROUP,
        False,
    ),
    "negative scenario: group does not exist": (
        Path("0041_create_admin_schema_and_group_permissions_view.sql"),
        "nonexistent_group",
        IdentityType.GROUP,
        False,
    ),
}


@pytest.mark.parametrize(
    "source_file,identity_name,identity_type,expected_result",
    negative_test_cases.values(),
    ids=negative_test_cases.keys(),
)
def test_identity_has_non_trivial_permissions_negative_cases(
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: Callable,
    random_schema: str,
    source_file: Path,
    identity_name: str,
    identity_type: IdentityType,
    expected_result: bool,
):
    with setup_and_reset_db(fixtures_for_setup=[source_file]):
        with mock.patch(
            "automation.handlers.redshift.Redshift._get_db_credentials",
            new_callable=PropertyMock,
            return_value=fixtures_db_credentials,
        ) as _:
            redshift_handler = Redshift()
            has_permissions = redshift_handler.identity_has_non_trivial_permissions(identity_name, identity_type)

            # Check that the identity has no non-trivial permissions
            assert has_permissions == expected_result
            assert has_permissions is False

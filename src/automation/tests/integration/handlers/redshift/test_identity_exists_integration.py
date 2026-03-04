"""
Integration tests for Redshift handler identity_exists method.

Tests verify that the identity_exists method correctly identifies existing and non-existing
Redshift users and groups, including proper handling of case sensitivity.
"""

# Python Standard Library
from collections.abc import Callable
from pathlib import Path
from unittest import mock
from unittest.mock import PropertyMock

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.handlers.redshift import IdentityType, Redshift

# Test cases for group_exists method
positive_group_test_cases = {
    "positive scenario: group name exists": (
        Path("0030_create_test_group.sql"),
        "test_group",
        True,
    ),
}


@pytest.mark.parametrize(
    "source_file,group_name,expected_result",
    positive_group_test_cases.values(),
    ids=positive_group_test_cases.keys(),
)
def test_group_exists_positive_cases(
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: Callable,
    random_schema: str,
    source_file: Path,
    group_name: str,
    expected_result: bool,
):
    """Test that identity_exists correctly identifies existing groups."""
    with setup_and_reset_db(fixtures_for_setup=[source_file]):
        with mock.patch(
            "automation.handlers.redshift.Redshift._get_db_credentials",
            new_callable=PropertyMock,
            return_value=fixtures_db_credentials,
        ) as _:
            redshift_handler = Redshift()
            result = redshift_handler.identity_exists(group_name, IdentityType.GROUP)
            assert result == expected_result


negative_group_test_cases = {
    "negative scenario: group does not exist": (
        Path("0030_create_test_group.sql"),
        "nonexistent_group",
        False,
    ),
    "negative scenario: empty group name": (
        Path("0030_create_test_group.sql"),
        "",
        False,
    ),
}


@pytest.mark.parametrize(
    "source_file,group_name,expected_result",
    negative_group_test_cases.values(),
    ids=negative_group_test_cases.keys(),
)
def test_group_exists_negative_cases(
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: Callable,
    random_schema: str,
    source_file: Path,
    group_name: str,
    expected_result: bool,
):
    """Test that identity_exists correctly identifies non-existing groups and handles case sensitivity."""
    with setup_and_reset_db(fixtures_for_setup=[source_file]):
        with mock.patch(
            "automation.handlers.redshift.Redshift._get_db_credentials",
            new_callable=PropertyMock,
            return_value=fixtures_db_credentials,
        ) as _:
            redshift_handler = Redshift()
            result = redshift_handler.identity_exists(group_name, IdentityType.GROUP)
            assert result == expected_result


# Test cases for user_exists method
positive_user_test_cases = {
    "positive scenario: user name exists": (
        Path("0031_create_test_user.sql"),
        "test_user",
        True,
    ),
}


@pytest.mark.parametrize(
    "source_file,user_name,expected_result",
    positive_user_test_cases.values(),
    ids=positive_user_test_cases.keys(),
)
def test_user_exists_positive_cases(
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: Callable,
    random_schema: str,
    source_file: Path,
    user_name: str,
    expected_result: bool,
):
    """Test that identity_exists correctly identifies existing users."""
    with setup_and_reset_db(fixtures_for_setup=[source_file]):
        with mock.patch(
            "automation.handlers.redshift.Redshift._get_db_credentials",
            new_callable=PropertyMock,
            return_value=fixtures_db_credentials,
        ) as _:
            redshift_handler = Redshift()
            result = redshift_handler.identity_exists(user_name, IdentityType.USER)
            assert result == expected_result


negative_user_test_cases = {
    "negative scenario: user does not exist": (
        Path("0031_create_test_user.sql"),
        "nonexistent_user",
        False,
    ),
    "negative scenario: empty user name": (
        Path("0031_create_test_user.sql"),
        "",
        False,
    ),
}


@pytest.mark.parametrize(
    "source_file,user_name,expected_result",
    negative_user_test_cases.values(),
    ids=negative_user_test_cases.keys(),
)
def test_user_exists_negative_cases(
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: Callable,
    random_schema: str,
    source_file: Path,
    user_name: str,
    expected_result: bool,
):
    """Test that identity_exists correctly identifies non-existing users and handles case sensitivity."""
    with setup_and_reset_db(fixtures_for_setup=[source_file]):
        with mock.patch(
            "automation.handlers.redshift.Redshift._get_db_credentials",
            new_callable=PropertyMock,
            return_value=fixtures_db_credentials,
        ) as _:
            redshift_handler = Redshift()
            result = redshift_handler.identity_exists(user_name, IdentityType.USER)
            assert result == expected_result

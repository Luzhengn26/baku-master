# Python Standard Library
from unittest.mock import Mock, PropertyMock, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.permissions_management import Checker, RequestedObject
from automation.logger import get_logger
from automation.models import CheckResult

automation_logger = get_logger("test")


@pytest.mark.parametrize(
    "requested_object, has_a_public_view, non_metadata_columns_not_exposed_in_public, expectation_check_result",
    [
        # Does not have a public view
        # Check passes
        (
            "etl_reporting.test_table_a",
            False,
            [],
            CheckResult(
                name="Requested object has some columns not exposed in public view",
                passed=True,
                description="`public.test_table_a` does not exist. Nothing to compare with",
            ),
        ),
        # Does have a public view,
        # but there are columns in the requested object that are not in public view
        # Check passes
        (
            "etl_reporting.test_table_b",
            True,
            ["columns", "not", "exposed", "in", "public"],
            CheckResult(
                name="Requested object has some columns not exposed in public view",
                passed=True,
                description="`public.test_table_b` does not expose the following column(s): `columns`, `not`, `exposed`, `in`, `public`",  # noqa: B950
            ),
        ),
        # Does have a public view,
        # and the two objects expose the same set of columns
        # Check does not pass
        (
            "etl_reporting.test_table_c",
            True,
            [],
            CheckResult(
                name="Requested object has some columns not exposed in public view",
                passed=False,
                description="public.test_table_c contains the same columns as etl_reporting.test_table_c",
            ),
        ),
    ],
)
@patch.multiple(
    "automation.generators.permissions_management.Checker",
    __init__=Mock(return_value=None),
)
def test_requested_object_is_equivalent_to_public_view(
    requested_object, has_a_public_view, non_metadata_columns_not_exposed_in_public, expectation_check_result
):

    with patch(
        "automation.generators.permissions_management.RequestedObject.has_a_public_view",
        return_value=has_a_public_view,
    ) as _:
        with patch(
            "automation.generators.permissions_management.RequestedObject.non_metadata_columns_not_exposed_in_public",
            new_callable=PropertyMock,
            return_value=non_metadata_columns_not_exposed_in_public,
        ) as _:
            requested_object = RequestedObject(requested_object)
            checker = Checker()
            checker.logger = automation_logger

            assert checker.requested_object_is_equivalent_to_public_view(requested_object) == expectation_check_result

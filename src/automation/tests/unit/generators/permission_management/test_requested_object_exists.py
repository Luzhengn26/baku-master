# Python Standard Library
from unittest.mock import Mock, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.permissions_management import Checker, RequestedObject
from automation.logger import get_logger
from automation.models import CheckResult

automation_logger = get_logger("test")


@pytest.mark.parametrize(
    "requested_object, object_exists, expectation_check_result",
    [
        (
            "public.adamantium_test",
            True,
            CheckResult(
                name="Requested object exists",
                passed=True,
                description="public.adamantium_test does exist",
            ),
        ),
        (
            "public.adamantium_test",
            False,
            CheckResult(
                name="Requested object exists",
                passed=False,
                description="public.adamantium_test does not exist",
            ),
        ),
    ],
)
@patch.multiple(
    "automation.generators.permissions_management.Checker",
    __init__=Mock(return_value=None),
)
def test_requested_object_exists(requested_object, object_exists, expectation_check_result):

    with patch(
        "automation.generators.permissions_management.RequestedObject.exists",
        return_value=object_exists,
    ) as _:
        requested_object = RequestedObject(requested_object)
        checker = Checker()
        checker.logger = automation_logger

        assert checker.requested_object_exists(requested_object) == expectation_check_result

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
    "requested_object, expectation_check_result",
    [
        (
            "public.adamantium_test",
            CheckResult(
                name="Requested object does not need AE approval",
                passed=True,
            ),
        ),
        (
            "dbt_staging.adamantium_test",
            CheckResult(
                name="Requested object does not need AE approval",
                description="Objects in `dbt_staging` or `dbt_intermediate` schema are not eligible for permission grants without explicit approval from AE team!",
                passed=False,
            ),
        ),
    ],
)
@patch.multiple(
    "automation.generators.permissions_management.Checker",
    __init__=Mock(return_value=None),
)
def test_requested_object_needs_ae_approval(requested_object, expectation_check_result):
    requested_object = RequestedObject(requested_object)
    checker = Checker()
    checker.logger = automation_logger

    assert checker.requested_object_needs_ae_approval(requested_object) == expectation_check_result

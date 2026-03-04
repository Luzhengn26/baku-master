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
    "requested_object, is_not_legacy, non_legacy_object_name, expectation_check_result",
    [
        (
            "etl_reporting.ast_test",
            False,
            "etl_reporting.astatium_test",
            CheckResult(
                name="Requested object is NOT legacy",
                passed=False,
                description="Cannot grant permission to legacy object! The non legacy object is `etl_reporting.astatium_test`",
            ),
        ),
        (
            "etl_reporting.astatium_test",
            True,
            "etl_reporting.astatium_test",
            CheckResult(
                name="Requested object is NOT legacy",
                passed=True,
            ),
        ),
        (
            "dbt_dev_pii_whatever.ast_model_v_3",
            True,
            None,
            CheckResult(
                name="Requested object is NOT legacy",
                passed=True,
            ),
        ),
    ],
)
@patch.multiple(
    "automation.generators.permissions_management.Checker",
    __init__=Mock(return_value=None),
)
def test_requested_object_is_not_legacy(
    requested_object, is_not_legacy, non_legacy_object_name, expectation_check_result
):

    with (
        patch(
            "automation.generators.permissions_management.RequestedObject.is_not_legacy",
            new_callable=PropertyMock,
            return_value=is_not_legacy,
        ),
        patch(
            "automation.generators.permissions_management.RequestedObject.non_legacy_object_name",
            new_callable=PropertyMock,
            return_value=non_legacy_object_name,
        ),
    ):
        requested_object = RequestedObject(requested_object)
        checker = Checker()
        checker.logger = automation_logger

        assert checker.requested_object_is_not_legacy(requested_object) == expectation_check_result

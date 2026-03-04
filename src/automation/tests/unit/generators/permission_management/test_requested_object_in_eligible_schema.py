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
                name="Requested object is NOT in redundant schema",
                description="We should not grant permissions to objects in public schema",
                passed=False,
            ),
        ),
        (
            "dev.adamantium_test",
            CheckResult(
                name="Requested object is NOT in redundant schema",
                description="We should not grant permissions to objects in dev schema",
                passed=False,
            ),
        ),
        (
            "ods.adamantium_test",
            CheckResult(
                name="Requested object is NOT in redundant schema",
                description="We should not grant permissions to objects in ods schema",
                passed=False,
            ),
        ),
        (
            "spark_data.adamantium_test",
            CheckResult(
                name="Requested object is NOT in redundant schema",
                description="We should not grant permissions to objects in spark_data schema",
                passed=False,
            ),
        ),
        (
            "none.adamantium_test",
            CheckResult(
                name="Requested object is NOT in redundant schema",
                description="We should not grant permissions to objects in none schema",
                passed=False,
            ),
        ),
        (
            "etl_reporting_depr.adamantium_test",
            CheckResult(
                name="Requested object is NOT in redundant schema",
                description="We should not grant permissions to objects in etl_reporting_depr schema",
                passed=False,
            ),
        ),
        (
            "etl_reporting.adamantium_test",
            CheckResult(
                name="Requested object is NOT in redundant schema",
                passed=True,
            ),
        ),
    ],
)
@patch.multiple(
    "automation.generators.permissions_management.Checker",
    __init__=Mock(return_value=None),
)
def test_requested_object_in_eligible_schema(requested_object, expectation_check_result):
    requested_object = RequestedObject(requested_object)
    checker = Checker()
    checker.logger = automation_logger

    assert checker.requested_object_in_eligible_schema(requested_object) == expectation_check_result

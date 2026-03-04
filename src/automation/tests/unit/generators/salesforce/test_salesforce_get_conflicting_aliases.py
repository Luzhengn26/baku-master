# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.salesforce.salesforce_data_source import SalesforceDataSource


@pytest.fixture
def data_source():
    return SalesforceDataSource(table_name="test_table")


@pytest.mark.parametrize(
    "columns, expected_conflicts",
    [
        (["UserId", "AccountId", "CreatedDate"], set()),
        (["UserId", "user_id", "AccountId", "account_id"], {"user_id", "account_id"}),
        (["UserId", "userId", "USER_ID", "AccountId"], {"user_id"}),
        ([], set()),
    ],
)
def test_get_conflicting_aliases(data_source, columns, expected_conflicts):
    actual_conflicts = data_source._get_conflicting_aliases(columns)
    assert actual_conflicts == expected_conflicts

# Python Standard Library
from datetime import datetime

# Third Party Dependencies
import pytest


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "columns": ["Name", "Id"],
            "entity": "Leads",
            "field_to_fetch_column": "LastModifiedDate",
            "fetch_start": "2015-04-30T23:01:01+00:00",
            "fetch_end": "2022-01-01T00:00:00+00:00",
            "max_batch_size": "1000",
            "expected_query": "SELECT Name, Id FROM Leads WHERE LastModifiedDate >= 2015-04-30T23:01:01+0000 AND LastModifiedDate < 2022-01-01T00:00:00+0000 ORDER BY LastModifiedDate LIMIT 1000",  # noqa: B950
        },
        {
            "columns": ["Name"],
            "entity": "Account",
            "field_to_fetch_column": "LastModifiedDate",
            "fetch_start": "2015-04-30T23:01:01+00:00",
            "fetch_end": "2022-01-01T00:00:00+00:00",
            "max_batch_size": "100000",
            "expected_query": "SELECT Name FROM Account WHERE LastModifiedDate >= 2015-04-30T23:01:01+0000 AND LastModifiedDate < 2022-01-01T00:00:00+0000 ORDER BY LastModifiedDate LIMIT 100000",  # noqa: B950
        },
    ],
)
def test_construct_query(test_set, salesforce_handler):
    actual_query = salesforce_handler._construct_query(
        test_set["columns"],
        test_set["entity"],
        test_set["field_to_fetch_column"],
        datetime.fromisoformat(test_set["fetch_start"]),
        datetime.fromisoformat(test_set["fetch_end"]),
        test_set["max_batch_size"],
    )
    assert test_set["expected_query"] == actual_query

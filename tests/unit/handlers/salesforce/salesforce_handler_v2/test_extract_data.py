# Python Standard Library
from unittest.mock import MagicMock

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.exceptions import QueryError


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "first_response": {
                "records": [],
                "done": True,
            },
            "second_response": "NA",
            "expected": [],
        },
        {
            "first_response": {
                "records": [
                    {"attributes": {"type": "Account", "url": "-url-"}, "Id": "001", "Name": "English Customer"},
                    {"attributes": {"type": "Account", "url": "-url-"}, "Id": "002", "Name": "German Customer"},
                    {"attributes": {"type": "Account", "url": "-url-"}, "Id": "003", "Name": "French Customer"},
                    {"attributes": {"type": "Account", "url": "-url-"}, "Id": "004", "Name": "Dutch Customer"},
                ],
                "done": True,
            },
            "second_response": "NA",
            "expected": [
                ("001", "English Customer"),
                ("002", "German Customer"),
                ("003", "French Customer"),
                ("004", "Dutch Customer"),
            ],
        },
        {
            "first_response": {
                "records": [
                    {"attributes": {"type": "Account", "url": "-url-"}, "Id": "001", "Name": "English Customer"},
                    {"attributes": {"type": "Account", "url": "-url-"}, "Id": "002", "Name": "German Customer"},
                    {"attributes": {"type": "Account", "url": "-url-"}, "Id": "003", "Name": "French Customer"},
                    {"attributes": {"type": "Account", "url": "-url-"}, "Id": "004", "Name": "Dutch Customer"},
                ],
                "done": False,
            },
            "second_response": {
                "records": [
                    {"attributes": {"type": "Account", "url": "-url-"}, "Id": "005", "Name": "Spanish Customer"},
                ],
                "done": True,
            },
            "expected": [
                ("001", "English Customer"),
                ("002", "German Customer"),
                ("003", "French Customer"),
                ("004", "Dutch Customer"),
                ("005", "Spanish Customer"),
            ],
        },
    ],
)
def test_extract_data(mocker, salesforce_handler, test_set):
    # Patch _conctruct_query method as its return value is not relevant for this test
    mocker.patch.object(
        salesforce_handler,
        "_construct_query",
        return_value="Not relevant for this test",
    )

    # Patch simple-salesforce's query
    mocker.patch.object(
        salesforce_handler.client,
        "query",
        return_value=test_set["first_response"],
    )

    # Patch simple-salesforce's query_more
    mocker.patch.object(
        salesforce_handler.client,
        "query_more",
        return_value=test_set["second_response"],
    )

    actual = salesforce_handler.extract_data(
        ["column"], "entity", "field_to_fetch_column", "fetch_start", "fetch_end", "max_batch_size"
    )
    assert actual == test_set["expected"]


def test_extract_data_raises_exception(mocker, salesforce_handler):
    # Patch _conctruct_query method as its return value is not relevant for this test
    mocker.patch.object(
        salesforce_handler,
        "_construct_query",
        return_value="Not relevant for this test",
    )

    # Patch SalesForcePy's query_more to raise AttributeError when called
    mocker.patch.object(
        salesforce_handler.client,
        "query_more",
        side_effect=Exception(),
    )

    # Patch logger.warning to evaluate whether warning was logged
    salesforce_handler.logger.warning = MagicMock()

    with pytest.raises(QueryError):
        salesforce_handler.extract_data(
            ["column"], "entity", "field_to_fetch_column", "fetch_start", "fetch_end", "max_batch_size"
        )

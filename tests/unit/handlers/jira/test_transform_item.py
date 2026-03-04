# Python Standard Library
from unittest.mock import Mock

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.jira import JiraHandler


@pytest.mark.parametrize(
    "item_type, expected_response",
    [
        (
            "unknown",
            {
                "field": "unknown",
                "from_value": "Value not stored in the DWH",
                "to_value": "Value not stored in the DWH",
            },
        ),
        (
            "assignee",
            {"field": "assignee", "from_value": "unique_id_1", "to_value": "unique_id_2"},
        ),
        (
            "reporter",
            {"field": "reporter", "from_value": "test_user_1", "to_value": "test_user_2"},
        ),
    ],
)
def test_transform_item_unknown(input_creds, valid_updates, item_type, users, expected_response, mocker):
    # instantiate a new handler
    handler = JiraHandler(**input_creds)
    handler.users = users

    item = Mock(spec=["field", "fromString", "toString"])

    if item_type == "assignee":
        item.field = "assignee"
        item.fromString = "test_user_1@n26.com"
        item.toString = "test_user_2@n26.com"
    elif item_type == "unknown":
        item.field = "unknown"
        item.fromString = "doesn't matter"
        item.toString = "doesn't matter"
    elif item_type == "reporter":
        item.field = "reporter"
        item.fromString = "test_user_1"
        item.toString = "test_user_2"

    assert handler._transform_item(item, valid_updates) == expected_response

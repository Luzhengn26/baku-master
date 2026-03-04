# Third Party Dependencies
import pytest

# Baku Dependencies
from config import Config


@pytest.mark.parametrize(
    "test_inputs, expected_results",
    [
        (  # Should scan with default limit
            {"table_name": "test_scan", "index_name": None},
            (
                [
                    {"partition_key": "12345", "value": "cookie", "created": "2023-05-31 04:05:22.697624"},
                    {"partition_key": "12345", "value": "foo", "created": "2023-06-15 14:38:20.490724"},
                    {"partition_key": "12345", "value": "bar", "created": "2023-06-16 09:12:20.477726"},
                    {"partition_key": "99999", "value": "coffee", "created": "2023-07-02 04:05:22.697624"},
                ],
                {"created": {"S": "2023-07-02 04:05:22.697624"}, "partition_key": {"S": "99999"}},
            ),
        ),
        (  # Should scan table custom limit
            {"table_name": "test_scan", "limit": 2, "index_name": None},
            (
                [
                    {"partition_key": "12345", "value": "cookie", "created": "2023-05-31 04:05:22.697624"},
                    {"partition_key": "12345", "value": "foo", "created": "2023-06-15 14:38:20.490724"},
                ],
                {"created": {"S": "2023-06-15 14:38:20.490724"}, "partition_key": {"S": "12345"}},
            ),
        ),
        (  # Should start scanning from specific point.
            {
                "table_name": "test_scan",
                "limit": 3,
                "index_name": None,
                "exclusive_start_key": {
                    "created": {"S": "2023-06-15 14:38:20.490724"},
                    "partition_key": {"S": "12345"},
                },
            },
            (
                [
                    {"partition_key": "12345", "value": "bar", "created": "2023-06-16 09:12:20.477726"},
                    {"partition_key": "99999", "value": "coffee", "created": "2023-07-02 04:05:22.697624"},
                ],
                {"created": {"S": "2023-07-02 04:05:22.697624"}, "partition_key": {"S": "99999"}},
            ),
        ),
        (  # Should scan indexes
            {
                "table_name": "test_scan",
                "limit": 3,
                "index_name": "test_index",
                "exclusive_start_key": {
                    "created": {"S": "2023-06-15 14:38:20.490724"},
                    "partition_key": {"S": "12345"},
                },
            },
            (
                [
                    {"partition_key": "12345", "value": "bar", "created": "2023-06-16 09:12:20.477726"},
                    {"partition_key": "99999", "value": "coffee", "created": "2023-07-02 04:05:22.697624"},
                ],
                {"created": {"S": "2023-07-02 04:05:22.697624"}, "partition_key": {"S": "99999"}},
            ),
        ),
        (  # Filter Items
            {
                "table_name": "test_scan",
                "limit": 3,
                "index_name": None,
                "exclusive_start_key": {
                    "created": {"S": "2023-05-31 04:05:22.697624"},
                    "partition_key": {"S": "12345"},
                },
                "filter_expression": "#c < :limit",
                "expression_attribute_names": {"#c": "created"},
                "expression_attribute_values": {":limit": {"S": "2023-07-01 00:00:00.000000"}},
            },
            (
                [
                    {"partition_key": "12345", "value": "foo", "created": "2023-06-15 14:38:20.490724"},
                    {"partition_key": "12345", "value": "bar", "created": "2023-06-16 09:12:20.477726"},
                ],
                {"created": {"S": "2023-07-02 04:05:22.697624"}, "partition_key": {"S": "99999"}},
            ),
        ),
        (  # Return return 'exclusive_start_key' as 'last_evaluated_key' if no items are found
            {
                "table_name": "test_scan",
                "limit": 3,
                "index_name": None,
                "exclusive_start_key": {
                    "created": {"S": "2023-07-02 04:05:22.697624"},
                    "partition_key": {"S": "99999"},
                },
            },
            (
                [],
                {"created": {"S": "2023-07-02 04:05:22.697624"}, "partition_key": {"S": "99999"}},
            ),
        ),
    ],
)
def test_scan(test_inputs, expected_results, config: Config, setup_and_reset_dynamodb) -> None:
    dynamodb_handler = config.secrets_handler.get_service("dynamodb", config.env_config)

    with setup_and_reset_dynamodb(dynamodb_handler.client):
        assert dynamodb_handler.scan(**test_inputs) == expected_results

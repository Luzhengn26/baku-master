# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.jobs.transform_raw_file.transformers import match_filters, parse_nested


def test_parse_nested():
    """Test nested parser with valid JSON"""
    data = {"field_1": "a", "field_2": "b", "nested_field": '{"x":1, "inner_nested": {"y": 2}}'}
    fields = ["field_1", "field_2", "nested_field.x", "nested_field.inner_nested.y"]
    result, runtime = parse_nested(row=data, fields=fields)
    assert result["nested_field"]["inner_nested"]["y"] == 2
    assert isinstance(result["nested_field"], dict)


@pytest.mark.parametrize(
    "filter_rules, expected_result",
    [
        ([{"field": "dynamodb.NewImage.EventType.S", "operator": "eq", "value": "instance.join"}], True),
        ([{"field": "dynamodb.NewImage.EventType.S", "operator": "eq", "value": "session.start"}], False),
        ([{"field": "eventType", "operator": "eq", "value": "INSERT"}], True),
        ([{"field": "eventType", "operator": "ne", "value": "INSERT"}], False),
        (
            [{"field": "dynamodb.NewImage.FieldsMap.M.addr\\.remote.S", "operator": "eq", "value": "10.0.1.67:52298"}],
            True,
        ),
        (
            [
                {"field": "eventType", "operator": "eq", "value": "INSERT"},
                {"field": "dynamodb.NewImage.CreatedAt.N", "operator": "eq", "value": "1694104986"},
            ],
            True,
        ),
        # missing key
        (
            [{"field": "dynamodb.NewImage.MissingKey.S", "operator": "eq", "value": "test"}],
            AttributeError,
        ),
    ],
)
def test_match_filters(filter_rules, expected_result):
    """Test match_filters with valid JSON"""
    data = {
        "eventType": "INSERT",
        "dynamodb": {
            "ApproximateCreationDateTime": 1694104986275,
            "Keys": {"EventIndex": {"N": "0"}, "SessionID": {"S": "e7a34123-990a-4c67-8070-11e22302aaa3"}},
            "NewImage": {
                "CreatedAtDate": {"S": "2023-09-07"},
                "FieldsMap": {
                    "M": {
                        "cluster_name": {"S": "teleport-staging-tech26.de"},
                        "addr.remote": {"S": "10.0.1.67:52298"},
                        "uid": {"S": "493d63a4-3357-4462-b474-94dc672d3b96"},
                        "code": {"S": "TJ002I"},
                        "role": {"S": "Instance"},
                    }
                },
                "EventType": {"S": "instance.join"},
                "EventNamespace": {"S": "default"},
                "CreatedAt": {"N": "1694104986"},
            },
            "SizeBytes": 506,
        },
    }
    # check corner case where expected_result is an exception
    if isinstance(expected_result, type(Exception)):
        with pytest.raises(expected_result):
            match_filters(row=data, filters=filter_rules)
    else:
        # check if the result is as expected
        is_matched = match_filters(row=data, filters=filter_rules)
        assert is_matched is expected_result


def test_parse_nested_original_message():
    """Small test with some audit log data related to Adamantium Audit log import
    This confirms the reason why we need the custom parser for Adamantium transaction_requests
    """
    data = {
        "field_1": "a",
        "field_2": "b",
        "row_data": '{"status": "PROCESSED", "original_message": "{\\"mptsMessageType\\":\\"auth\\"}"}',
    }
    fields = ["field_1", "field_2", "row_data.status", "row_data.original_message.mptsMessageType"]
    result, runtime = parse_nested(row=data, fields=fields)

    assert result["field_1"] == "a"
    assert result["field_2"] == "b"
    assert result["row_data"]["status"] == "PROCESSED"
    assert result["row_data"]["original_message"] == '{"mptsMessageType":"auth"}'
    # This would need to be a dict type in order for parse_nested to work for Adamantium_Transaction_Requests
    assert isinstance(result["row_data"]["original_message"], str)

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.jobs.transform_raw_file.decoders import decode_adamantium_transaction_requests


@pytest.mark.parametrize(
    "input_row,expected_row",
    [
        # tokenRequestor is presented
        (
            '1\t2024-10-01 00:48:01.677519+00:00\tpartitions\tpublic__transaction_requests__2024_10_01\tU\t"'
            '{""created"": ""2024-10-01T00:48:01.609339+00:00"", '
            '""error_reason"": null, '
            '""original_message"": ""{'
            '\\""transactionDateTime\\"":[2024,9,30,17,29,9],'
            '\\""tokenRequestor\\"":{\\""id\\"":\\""00000001111\\"",\\""name\\"":\\""UNKNOWN\\""},'
            '\\""additionalData\\"":null}""'
            '}"\t22b4e065-531a-4e16-844b-718772c6fe88\r\n',
            {
                "event_id": "1",
                "rev_timestamp": "2024-10-01 00:48:01.677519+00:00",
                "schema": "partitions",
                "table": "public__transaction_requests__2024_10_01",
                "operation": "U",
                "row_data": {
                    "created": "2024-10-01T00:48:01.609339+00:00",
                    "error_reason": None,
                    "original_message": {
                        "transactionDateTime": [2024, 9, 30, 17, 29, 9],
                        "tokenRequestor": {"id": "00000001111", "name": "UNKNOWN"},
                        "additionalData": None,
                    },
                },
                "batch_id": "22b4e065-531a-4e16-844b-718772c6fe88",
            },
        ),
        # tokenRequestor is completely missing
        (
            '2\t2024-10-01 00:48:01.677519+00:00\tpartitions\tpublic__transaction_requests__2024_10_01\tU\t"'
            '{""created"": ""2024-10-01T00:48:01.609339+00:00"", '
            '""error_reason"": null, '
            '""original_message"": ""{'
            '\\""transactionDateTime\\"":[2024,9,30,17,29,9],'
            '\\""additionalData\\"":null}""'
            '}"\t22b4e065-531a-4e16-844b-718772c6fe88\r\n',
            {
                "event_id": "2",
                "rev_timestamp": "2024-10-01 00:48:01.677519+00:00",
                "schema": "partitions",
                "table": "public__transaction_requests__2024_10_01",
                "operation": "U",
                "row_data": {
                    "created": "2024-10-01T00:48:01.609339+00:00",
                    "error_reason": None,
                    "original_message": {"transactionDateTime": [2024, 9, 30, 17, 29, 9], "additionalData": None},
                },
                "batch_id": "22b4e065-531a-4e16-844b-718772c6fe88",
            },
        ),
        # tokenRequestor is null
        (
            '3\t2024-10-01 00:48:01.677519+00:00\tpartitions\tpublic__transaction_requests__2024_10_01\tU\t"'
            '{""created"": ""2024-10-01T00:48:01.609339+00:00"", '
            '""error_reason"": null, '
            '""original_message"": ""{'
            '\\""transactionDateTime\\"":[2024,9,30,17,29,9],'
            '\\""tokenRequestor\\"":null,'
            '\\""additionalData\\"":null}""'
            '}"\t22b4e065-531a-4e16-844b-718772c6fe88\r\n',
            {
                "event_id": "3",
                "rev_timestamp": "2024-10-01 00:48:01.677519+00:00",
                "schema": "partitions",
                "table": "public__transaction_requests__2024_10_01",
                "operation": "U",
                "row_data": {
                    "created": "2024-10-01T00:48:01.609339+00:00",
                    "error_reason": None,
                    "original_message": {
                        "transactionDateTime": [2024, 9, 30, 17, 29, 9],
                        "tokenRequestor": None,
                        "additionalData": None,
                    },
                },
                "batch_id": "22b4e065-531a-4e16-844b-718772c6fe88",
            },
        ),
        # original_message is empty dict
        (
            '4\t2024-10-01 00:48:01.677519+00:00\tpartitions\tpublic__transaction_requests__2024_10_01\tU\t"'
            '{""created"": ""2024-10-01T00:48:01.609339+00:00"", '
            '""error_reason"": null, '
            '""original_message"": ""{}'
            '""}"\t22b4e065-531a-4e16-844b-718772c6fe88\r\n',
            {
                "event_id": "4",
                "rev_timestamp": "2024-10-01 00:48:01.677519+00:00",
                "schema": "partitions",
                "table": "public__transaction_requests__2024_10_01",
                "operation": "U",
                "row_data": {
                    "created": "2024-10-01T00:48:01.609339+00:00",
                    "error_reason": None,
                    "original_message": {},
                },
                "batch_id": "22b4e065-531a-4e16-844b-718772c6fe88",
            },
        ),
        # original_message is not defined at all
        (
            '5\t2024-10-01 00:48:01.677519+00:00\tpartitions\tpublic__transaction_requests__2024_10_01\tU\t"'
            "{"
            '""created"": ""2024-10-01T00:48:01.609339+00:00"", '
            '""error_reason"": null '
            '}"'
            "\t22b4e065-531a-4e16-844b-718772c6fe88\r\n",
            {
                "event_id": "5",
                "rev_timestamp": "2024-10-01 00:48:01.677519+00:00",
                "schema": "partitions",
                "table": "public__transaction_requests__2024_10_01",
                "operation": "U",
                "row_data": {
                    "created": "2024-10-01T00:48:01.609339+00:00",
                    "error_reason": None,
                },
                "batch_id": "22b4e065-531a-4e16-844b-718772c6fe88",
            },
        ),
    ],
)
def test_parse_adamantium_transaction_requests_record(input_row: str, expected_row: dict):
    """Test for the custom decoder for adamantium transaction requests audit log"""
    delimiter = "\t"
    nullchar = "\\N"
    quotechar = '"'
    quoting = 0
    input_fields = ["event_id", "rev_timestamp", "schema", "table", "operation", "row_data", "batch_id"]
    output_fields = [
        "event_id",
        "rev_timestamp",
        "schema",
        "table",
        "row_data.status",
        "row_data.original_message.mptsMessageType",
        "row_data.original_message.tokenRequestor.id",
        "row_data.original_message.tokenRequestor.name",
    ]
    row_b = input_row.encode("utf-8")
    result, runtime = decode_adamantium_transaction_requests.decode(
        msg=row_b,
        delimiter=delimiter,
        nullchar=nullchar,
        quotechar=quotechar,
        quoting=quoting,
        fields=input_fields,
        output_fields=output_fields,
    )
    assert result == expected_row

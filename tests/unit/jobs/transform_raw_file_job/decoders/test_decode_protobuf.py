# Python Standard Library
import io

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import utils
from baku.jobs.transform_raw_file.decoders import decode_protobuf
from baku.jobs.transform_raw_file.readers import kinesis_raw_file_reader


def read_raw_message(file_in: io.BytesIO):
    """same as what we have in kinesis_raw_file_reader minus the URI based storage handler part"""
    number_of_messages = utils.int_from_bytes(file_in.read(8))
    yield from kinesis_raw_file_reader._read_chunks_of_raw_format(file_in, number_of_messages)


@pytest.mark.parametrize(
    "input_fields, expected",
    [
        (
            [
                "user_agent",
                "user_ip",
                "user_id",
                "user_locale",
                "device_token",
                "method",
                "path",
                "time",
            ],
            {
                "user_agent": "pytest",
                "user_ip": "localhost",
                "user_id": "9799ed77-049e-4fb4-ace4-73b20158e6da",
                "user_locale": "Berlin",
                "device_token": "Work_Computer",
                "method": "GET",
                "path": "/Working/",
                "time": "seconds: 1611053729\nnanos: 10000000\n",
            },
        ),
        (["time.seconds"], {"time": {"seconds": "1611053729"}}),
        (["time"], {"time": "seconds: 1611053729\nnanos: 10000000\n"}),
        (["time::DateTime"], {"time::DateTime": "2021-01-19 10:55:29.010000+00:00"}),
    ],
)
def test_decode_protobuf(input_fields, expected):

    # this binary data is in kinesis Baku format (we know this because we can see a shardId)
    # We use BytesIO since it has file handler operations like seek available

    raw_kinesis_data = io.BytesIO(
        b"\x00\x00\x00\x00\x00\x00\x00\x01\x00\x00\x00\x14shardId-000000000010"
        b"\x00\x00\x00\x07user_id\x00\x00\x00849611803617304000174646463216362162579590613212279603362"
        b'\x00\x00\x00\x00\x00\x00\x00m\n\x06pytest\x12\tlocalhost\x1a$9799ed77-049e-4fb4-ace4-73b20158e6da"'
        b"\x06Berlin*\rWork_Computer2\x0b\x08\xa1\xf5\x9a\x80\x06\x10\x80\xad\xe2\x04:\x03GETB\t/Working/"
    )

    output = [x for x in read_raw_message(raw_kinesis_data)]

    # kinesis schema is [shardId, partitionKey, SequenceNumber, MessageBytes]
    # the protobuf is stored in the last index position of the list
    raw_test_proto = output[0][3]

    protobuf_class_name = "n26.proto.app.hassium.v1.customer_http_request_pb2.CustomerHttpRequest"
    result, _ = decode_protobuf.decode(
        msg=raw_test_proto, proto_message=protobuf_class_name, fields=input_fields, nullchar="\\N"
    )

    assert result == expected

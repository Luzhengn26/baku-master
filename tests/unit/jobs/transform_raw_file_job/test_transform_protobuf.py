# Python Standard Library
import uuid
from datetime import datetime, timedelta
from unittest.mock import call, patch

# Third Party Dependencies
import pytest
from freezegun import freeze_time

# Baku Dependencies
from baku.jobs import TransformRawFileJob

# freezegun must stay at 1.0.0 for this test to not freeze

batch_id = str(uuid.uuid4())


@freeze_time("2021-01-28 15:00:15")
@pytest.mark.parametrize(
    "input_fields, expected_call",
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
                "time.seconds",
                "time.nanos",
            ],
            [
                "shardId-000000000010",
                "49611803617304000174646463216362162579590613212279603362",
                "pytest",
                "localhost",
                "9799ed77-049e-4fb4-ace4-73b20158e6da",
                "Berlin",
                "Work_Computer",
                "GET",
                "/Working/",
                "1611053729",
                "10000000",
                batch_id,
            ],
        ),
        (
            ["user_agent", "user_ip", "user_id", "user_locale", "device_token", "method", "path", "time::DateTime"],
            [
                "shardId-000000000010",
                "49611803617304000174646463216362162579590613212279603362",
                "pytest",
                "localhost",
                "9799ed77-049e-4fb4-ace4-73b20158e6da",
                "Berlin",
                "Work_Computer",
                "GET",
                "/Working/",
                "2021-01-19 10:55:29.010000+00:00",
                batch_id,
            ],
        ),
    ],
)
def test_transform_protobuf(
    root_path,
    metadata_handler,
    secrets_handler,
    catalog_handler,
    env_config,
    logger,
    job_params,
    storage_handler,
    mocker,
    input_fields,
    expected_call,
):
    job_params["params"]["input"]["format"] = "protobuf"
    job_params["params"]["input"]["message"] = "n26.proto.app.hassium.v1.customer_http_request_pb2.CustomerHttpRequest"
    job_params["params"]["input"]["fields"] = input_fields
    job_params["params"]["output"]["header"] = True
    # wrap input fields in standard additional output fields
    computed_output_fields = ["shard_id", "sequence_number", *input_fields, "batch_id"]
    job_params["params"]["output"]["fields"] = computed_output_fields
    job_params["params"]["destination_path"] = "/csv/v1"

    job = TransformRawFileJob(
        name="test_transform_file_job",
        pipeline_id=str(uuid.uuid4()),
        pipeline_name="test_transform_protobuf",
        pipeline_lock_key="test_transform_protobuf_test_test",
        params=job_params,
        env_config=env_config,
        secrets_handler=secrets_handler,
        metadata_handler=metadata_handler,
        logger=logger,
        pipeline_base_directory=root_path,
        id=None,
    )

    # Mock handlers to avoid external calls
    job._get_source_handler = lambda *args: storage_handler
    job._get_destination_handler = lambda *args: storage_handler
    job._get_catalog_handler = lambda *args: catalog_handler

    # Simulates one file in the catalog to be processed by the transformer.
    catalog_handler.get_s3_files_to_process = lambda **kwargs: [
        (
            str(uuid.uuid4()),
            "n26-test",
            "raw/v1/objects.raw.gz",
            "1",
            None,
            str(datetime.now() - timedelta(hours=1)),
            None,
        )
    ]

    # Simulates a bytes sequence of a kinesis record containg a protobuf object.
    # @see: https://github.com/n26/baku/blob/master/src/baku/jobs/extract_kinesis_stream_job.py#L250-L274
    storage_handler.read_data = (
        b"\x00\x00\x00\x00\x00\x00\x00\x01\x00\x00\x00\x14shardId-000000000010"
        b"\x00\x00\x00\x07user_id"
        b"\x00\x00\x00849611803617304000174646463216362162579590613212279603362"
        b"\x00\x00\x00\x00\x00\x00\x00m\n\x06pytest\x12\tlocalhost"
        b'\x1a$9799ed77-049e-4fb4-ace4-73b20158e6da"'
        b"\x06Berlin*\rWork_Computer2\x0b\x08\xa1\xf5\x9a\x80\x06\x10\x80\xad\xe2\x04:"
        b"\x03GETB\t/Working/"
    )

    with patch("csv.writer", return_value=storage_handler.writer):
        with patch("uuid.uuid4", return_value=batch_id):
            job.run()

            assert storage_handler.written_files == [
                f"s3://n26-test/csv/v1/{batch_id}_1611846015000.csv.gz",
            ]

            storage_handler.writer.writerow.assert_has_calls(
                [
                    call(computed_output_fields),
                    call(expected_call),
                ]
            )


def test_v2_binary_format_encode_and_decode():
    """Test input/output of the binary format that we use to store kinesis/protobuf data in S3.
    v2 indicates that this is the second version of this internal format"""
    # Python Standard Library
    import io

    # Baku Dependencies
    from baku.jobs.extract_kinesis_stream_job import convert_to_length_delimited_record_v2
    from baku.jobs.transform_raw_file.readers.kinesis_raw_file_reader import _read_chunks_of_raw_format
    from baku.jobs.utils import convert_records_to_raw

    shard_id = "shard-00000"
    partition_key = "abc"
    sequence_number = "444444444444445555555555555556666666666666"
    data_blob = b"my_test_data"

    output = convert_to_length_delimited_record_v2(
        shard_id=shard_id, partition_key=partition_key, sequence_number=sequence_number, data=data_blob
    )
    v2_file = convert_records_to_raw([output])

    # for file operations
    f = io.BytesIO(v2_file)
    f.seek(0)

    reader = _read_chunks_of_raw_format(file_handler=f, n_total_messages=1)
    decoded_message = next(reader)

    assert decoded_message[0] == shard_id
    assert decoded_message[1] == partition_key
    assert decoded_message[2] == sequence_number
    assert decoded_message[3] == data_blob

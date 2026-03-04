# Python Standard Library
import os
from collections import defaultdict

# Third Party Dependencies
import pytest


def test_invalid_sequence_number(kinesis_handler, stream_name, kinesis_stream):
    """
    test the _get_shard_iterator method with invalid_seq_number (completely invalid value)
    """
    with pytest.raises(kinesis_handler.client.exceptions.ValidationException):
        invalid_seq_number = "abc"
        shard = kinesis_stream[0]

        kinesis_handler._get_shard_iterator(
            stream=stream_name,
            shard=shard,
            sequence_number=invalid_seq_number,
        )


def test_sequence_number_from_another_stream(kinesis_handler, stream_name, kinesis_stream):
    """
    test the _get_shard_iterator method with invalid_seq_number (valid format, but does not belong to current stream)
    """
    with pytest.raises(kinesis_handler.client.exceptions.InvalidArgumentException):
        invalid_seq_number = "49648054648030688423113867705740119366733775350486007810"
        shard = kinesis_stream[0]

        kinesis_handler._get_shard_iterator(
            stream=stream_name,
            shard=shard,
            sequence_number=invalid_seq_number,
        )


def test_invalid_shard(kinesis_handler, stream_name, kinesis_stream):
    """
    test the _get_shard_iterator method with invalid_shard
    """
    with pytest.raises(kinesis_handler.client.exceptions.ResourceNotFoundException):
        invalid_shard = "12345"
        kinesis_handler._get_shard_iterator(
            stream=stream_name,
            shard=invalid_shard,
            sequence_number=None,
        )


def test_kinesis_describe_method(
    kinesis_handler, stream_name, kinesis_client, kinesis_stream, add_data_to_stream_fixture
):
    """
    test the KinesisHandler.describe_stream method
    """
    stream_description = kinesis_handler.describe_stream(stream_name)
    assert stream_description["StreamName"] == stream_name
    assert stream_description["StreamStatus"] == "ACTIVE"
    assert len(stream_description["Shards"]) == len(kinesis_stream)
    assert all([shard["ShardId"] in kinesis_stream for shard in stream_description["Shards"]])
    for shard in stream_description["Shards"]:
        assert shard["ShardId"] in kinesis_stream


def test_kinesis_handler(kinesis_handler, stream_name, kinesis_client, kinesis_stream, add_data_to_stream_fixture):
    """test extracting data from stream with KinesisHandler
    * contains tests for the following
        * extracting data without sequence number
        * extracting data with sequence number
        * batch and api limits are observed and that all data added to stream is extracted
    """
    input_data_1 = [os.urandom(4) for _ in range(20)]
    sequences_1 = add_data_to_stream_fixture(kinesis_client, stream_name, input_data_1)
    records_by_shard = defaultdict(list)
    for shard in kinesis_stream:
        # get records returns a generator yielding dictionaries with keys 'Data' and 'SequenceNumber'
        batch = kinesis_handler.get_records(
            stream=stream_name,
            shard=shard,
            sequence_number=None,
            max_records_per_request=200,
            batch_limit=200,
        )
        records_by_shard[shard].extend(batch)

    # Save sequence number for the next get_records call
    seq_num_per_shard = defaultdict(lambda: "0")
    for shard in records_by_shard.keys():
        for record in records_by_shard[shard]:
            seq_num_per_shard[shard] = max(record["SequenceNumber"], seq_num_per_shard[shard])
            assert record["Data"] in input_data_1, f"{record} not in data found in returned stream data"
            assert record["SequenceNumber"] in sequences_1[shard], "input and output sequence numbers should match"

    assert sum(len(records) for shard, records in records_by_shard.items()) == len(
        input_data_1
    ), "handler did not extract all expected records"

    input_data_2 = [os.urandom(4) for _ in range(100)]
    sequences_2 = add_data_to_stream_fixture(kinesis_client, stream_name, input_data_2)

    records_by_shard = defaultdict(list)
    for shard in kinesis_stream:
        batch = kinesis_handler.get_records(
            stream=stream_name,
            shard=shard,
            sequence_number=seq_num_per_shard[shard],
            max_records_per_request=10,
            batch_limit=30,  # for testing it should be a multiple of the get_records_api_limit
        )
        records_by_shard[shard].extend(batch)

    # we extracted 100 records per shard so there should be 200 records
    assert (
        sum(len(records) for shard, records in records_by_shard.items()) == 60
    ), "handler did not extract all expected records"

    seq_num_per_shard = defaultdict(lambda: "0")
    for shard in kinesis_stream:
        for record in records_by_shard[shard]:
            seq_num_per_shard[shard] = max(record["SequenceNumber"], seq_num_per_shard[shard])
            assert record["Data"] in input_data_2, f"{record} not in data found in returned stream data"
            assert record["Data"] not in input_data_1, f"{record} not in data found in returned stream data"
            assert record["SequenceNumber"] in sequences_2[shard], "input and output sequence numbers should match"

    # Fetch data using max sequence number from last iteration
    # This should get the last 100 records from `input_data_2`
    records_by_shard = defaultdict(list)
    for shard in kinesis_stream:
        batch = kinesis_handler.get_records(
            stream=stream_name,
            shard=shard,
            sequence_number=seq_num_per_shard[shard],
            max_records_per_request=10,
            batch_limit=100,
        )
        records_by_shard[shard].extend(batch)

    for shard in kinesis_stream:
        for record in records_by_shard[shard]:
            assert record["Data"] in input_data_2, "Record not from input batch 2 found"
            assert record["Data"] not in input_data_1, "Data from wrong part of the stream extracted"

    assert (
        sum(len(records) for shard, records in records_by_shard.items()) == 40
    ), "handler did not extract all expected records"

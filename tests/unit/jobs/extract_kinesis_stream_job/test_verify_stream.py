# Python Standard Library
from unittest.mock import patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.stream import KinesisHandler


@pytest.mark.parametrize(
    "kinesis_shard_list, job_total_expected_shards_in_stream, job_shards, expected_result",
    [
        # Default setup, no parallel pipelines setup, we expect two shards and we get two
        (
            [{"ShardId": "shardId-000000000000"}, {"ShardId": "shardId-000000000001"}],
            None,
            ["shardId-000000000000", "shardId-000000000001"],
            True,
        ),
        # No parallel pipelines setup, the job_total_expected_shards_in_stream is kinda optional
        (
            [{"ShardId": "shardId-000000000000"}, {"ShardId": "shardId-000000000001"}],
            2,
            ["shardId-000000000000", "shardId-000000000001"],
            True,
        ),
        # No parallel pipeline setup, there's a share in Kinesis we don't know about in our config
        (
            [
                {"ShardId": "shardId-000000000000"},
                {"ShardId": "shardId-000000000001"},
                {"ShardId": "shardId-000000000099"},
            ],
            None,
            [
                "shardId-000000000000",
                "shardId-000000000001",
            ],
            False,
        ),
        # No parallel pipeline setup, there's a share in Kinesis we don't know about in our config + parameter included
        (
            [
                {"ShardId": "shardId-000000000000"},
                {"ShardId": "shardId-000000000001"},
                {"ShardId": "shardId-000000000099"},
            ],
            2,
            ["shardId-000000000000", "shardId-000000000001"],
            False,
        ),
        # Parallel pipeline setup, we're aware of 4 shards and we're extracting from 2 of them
        (
            [
                {"ShardId": "shardId-000000000000"},
                {"ShardId": "shardId-000000000001"},
                {"ShardId": "shardId-000000000002"},
                {"ShardId": "shardId-000000000003"},
            ],
            4,
            [
                "shardId-000000000000",
                "shardId-000000000001",
            ],
            True,
        ),
        # Parallel pipeline setup, we messed up our config and specified 42 shards instead of 4
        # and we're extracting from 2 of them
        (
            [
                {"ShardId": "shardId-000000000000"},
                {"ShardId": "shardId-000000000001"},
                {"ShardId": "shardId-000000000002"},
                {"ShardId": "shardId-000000000003"},
            ],
            42,
            [
                "shardId-000000000000",
                "shardId-000000000001",
            ],
            False,
        ),
        # Parallel pipeline setup, we're aware of 4 shards, we're extracting from 2 but there's a new shard in
        # Kinesis we don't know about
        (
            [
                {"ShardId": "shardId-000000000000"},
                {"ShardId": "shardId-000000000001"},
                {"ShardId": "shardId-000000000002"},
                {"ShardId": "shardId-000000000003"},
                {"ShardId": "shardId-000000000099"},
            ],
            4,
            [
                "shardId-000000000000",
                "shardId-000000000001",
            ],
            False,
        ),
    ],
)
def test_verify_stream(
    extract_kinesis_job, kinesis_shard_list, job_total_expected_shards_in_stream, job_shards, expected_result
):
    extract_kinesis_job.shards = job_shards
    extract_kinesis_job.total_expected_shards_in_stream = job_total_expected_shards_in_stream
    with patch(
        "baku.handlers.stream.KinesisHandler.describe_stream",
        return_value={
            "StreamStatus": "ACTIVE",
            "Shards": kinesis_shard_list,
        },
    ):

        kinesis_handler = KinesisHandler("us-east-1", None)
        result = extract_kinesis_job._verify_stream(kinesis_handler)

        assert result == expected_result

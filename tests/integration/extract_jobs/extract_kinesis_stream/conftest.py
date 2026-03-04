# Python Standard Library
import datetime as dt
import os
import random
import string
import time
import uuid
from collections import defaultdict
from logging import Logger

# Third Party Dependencies
import boto3
import pytest

# used to generate test messages in generate_pb_message()
from n26.proto.app.hassium.v1.customer_http_request_pb2 import CustomerHttpRequest

# Baku Dependencies
from baku.handlers.stream import KinesisHandler


@pytest.fixture(scope="session")
def aws_region():
    return os.getenv("AWS_S3_REGION")


@pytest.fixture(scope="session")
def kinesis_endpoint():
    return os.getenv("LOCALSTACK_HOSTNAME")


@pytest.fixture(scope="session")
def seed():
    random.seed(10)


@pytest.fixture
def stream_name():
    stmp = dt.datetime.now().strftime("%Y-%m-%d-%H%M%S%f")
    random_str = "".join(random.choices(string.ascii_lowercase, k=3))
    return f"test-stream-{stmp}-{random_str}"


@pytest.fixture
def baku_s3_streams(config):
    secrets_handler = config.secrets_handler()
    return secrets_handler.get_service("baku_s3_streams", config.env_config)


@pytest.fixture
def kinesis_handler(aws_region: str, kinesis_endpoint: str):
    return KinesisHandler(aws_region_name=aws_region, endpoint_url=kinesis_endpoint)


@pytest.fixture
def kinesis_client(aws_region: str, kinesis_endpoint: str):
    return boto3.client("kinesis", region_name=aws_region, endpoint_url=kinesis_endpoint)


def wait_for_stream(
    expected_shard_count: int, ks_client, stream_name: str, logger: Logger, retries: int = 30, timeout: float = 0.5
):
    """wait until the stream is active"""
    for i in range(retries):
        try:
            response = ks_client.describe_stream(StreamName=stream_name)
            if response["StreamDescription"]["StreamStatus"] == "ACTIVE":
                assert response["StreamDescription"]["StreamName"] == stream_name
                assert len(response["StreamDescription"]["Shards"]) == expected_shard_count
                return response
        except Exception:
            logger.info(f"{i+1}) the stream is not active yet")
        time.sleep(timeout)
    raise RuntimeError(f"Stream not 'ACTIVE' after {retries} iterations")


@pytest.fixture
def kinesis_stream(kinesis_client, stream_name: str, logger: Logger, expected_shard_count: int = 2):
    """create a 'new' stream and wait for it to be ACTIVE"""
    try:
        kinesis_client.create_stream(StreamName=stream_name, ShardCount=expected_shard_count)
        response = wait_for_stream(expected_shard_count, kinesis_client, stream_name, logger)
        # Add a small delay to ensure the stream is fully set up before yielding
        time.sleep(0.5)
        yield [s["ShardId"] for s in response["StreamDescription"]["Shards"]]
    except Exception as e:
        logger.error(f"Failure in the stream {stream_name} setup: {e}")
        raise e
    finally:
        kinesis_client.delete_stream(StreamName=stream_name, EnforceConsumerDeletion=False)


# https://stackoverflow.com/questions/33508060/create-and-import-helper-functions-in-tests-without-creating-packages-in-test-di
@pytest.fixture
def add_data_to_stream_fixture(logger, seed):
    def add_data_to_stream(ks_client, stream_name: str, messages: list) -> defaultdict:
        # helper method for running the tests
        data = defaultdict(list)
        for i, message in enumerate(messages):
            partition_key = random.choice(string.ascii_letters)
            response = ks_client.put_record(
                StreamName=stream_name, Data=message, PartitionKey=partition_key
            )  # make partition choice random
            data[response["ShardId"]].append(response["SequenceNumber"])
            if i % 100 == 0:
                logger.info(f"progress : {i} records added")

        # wait for Kinesis/Localstack to make all records available before reading
        time.sleep(0.5)
        return data

    return add_data_to_stream


@pytest.fixture
def generate_pb_message():
    def generate_message():
        protobuf = CustomerHttpRequest()
        protobuf.user_agent = "pytest"
        protobuf.user_ip = "localhost"
        protobuf.user_id = str(uuid.uuid4())
        protobuf.user_locale = "Berlin"
        protobuf.device_token = "Work_Computer"
        protobuf.method = "GET"
        protobuf.path = "/Working/"
        protobuf.time.seconds = int(time.time())
        protobuf.time.nanos = 10000000
        return protobuf.SerializeToString(deterministic=True)

    return generate_message

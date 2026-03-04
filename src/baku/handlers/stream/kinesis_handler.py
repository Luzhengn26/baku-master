# Python Standard Library
import logging
import os
from collections.abc import Generator

# Third Party Dependencies
import boto3
from botocore.exceptions import ClientError

# Baku Dependencies
from baku.utils import retry


class KinesisHandler:

    driver = "Kinesis"

    def __init__(self, aws_region_name: str, endpoint_url: str | None = None, logger: logging.Logger | None = None):
        self.logger = logger if logger else logging.getLogger(__name__)
        self.logger.debug(f"creating a Kinesis handler with params: {aws_region_name=}, {endpoint_url=}")
        if endpoint_url:
            # this condition is to enable usage of this class with localstack
            if os.getenv("N26_ENV") not in ("dev", "local"):
                raise Exception("Arg `endpoint_url` intended only for local test use")
            self.client = boto3.client("kinesis", region_name=aws_region_name, endpoint_url=endpoint_url)
        else:
            self.client = boto3.client("kinesis", region_name=aws_region_name)

    def _get_shard_iterator(self, stream: str, shard: str, sequence_number: str | None = None) -> str:
        """
        Hard coded with behaviour we want
        Let's hide this from public API since it's an annoying piece of indirection from AWS
        """
        try:
            if sequence_number:
                # if we have a previous sequence number, then get the records starting after this
                response = self.client.get_shard_iterator(
                    StreamName=stream,
                    ShardId=shard,
                    ShardIteratorType="AFTER_SEQUENCE_NUMBER",
                    StartingSequenceNumber=sequence_number,
                )
            else:
                # if we don't have a previous sequence number start at the oldest
                # part of the stream (horizon)
                response = self.client.get_shard_iterator(
                    StreamName=stream,
                    ShardId=shard,
                    ShardIteratorType="TRIM_HORIZON",
                )
            return response["ShardIterator"]
        except (self.client.exceptions.ValidationException, self.client.exceptions.InvalidArgumentException) as e:
            self.logger.exception(f"Invalid sequence number {sequence_number=} for {stream=}, {shard=}", exc_info=True)
            raise e
        except self.client.exceptions.ResourceNotFoundException as e:
            self.logger.exception(f"Could not find {stream=} and {shard=}", exc_info=True)
            raise e
        except self.client.exceptions.AccessDeniedException as e:
            self.logger.exception(f"Access denied for {stream=} and {shard=}", exc_info=True)
            raise e
        except ClientError as e:
            # ClientError is a base exception, handle an arbitrary kinesis exception here
            self.logger.exception(f"Failed to create shard iterator for {stream=} and {shard=}", exc_info=True)
            raise e

    def describe_stream(self, stream: str) -> dict:
        """Only interested in StreamStatus and the Shard list"""
        response = self.client.describe_stream(StreamName=stream)
        return {
            "StreamName": response["StreamDescription"]["StreamName"],
            "StreamStatus": response["StreamDescription"]["StreamStatus"],
            "Shards": response["StreamDescription"]["Shards"],
        }

    @retry(retries=10, delay=2, jitter=(0, 5), exponential_backoff=True, exceptions_to_handle=ClientError)
    def _get_records(self, shard_iterator: str, limit: int) -> dict:
        """
        A wrapper around kinesis client.get_records method which provides exception handling and retries
        Parameters
        ----------
        shard_iterator shard iterator name
        limit          number of messages to request in one call

        Returns        a dict with response
        -------
        """
        return self.client.get_records(ShardIterator=shard_iterator, Limit=limit)

    def get_records(
        self,
        stream: str,
        shard: str,
        sequence_number: str | None,
        max_records_per_request: int = 10000,
        batch_limit: int = 100000,
        zero_records_return_limit: int = 10,
        extract_iterations_limit: int = 200,
    ) -> Generator[dict]:
        """
        Args:
            stream: Stream name
            shard:  ShardId name
            sequence_number: sequence_number to specify position from stream to read from
                            if it's None then we need to find the oldest position to read from
            max_records_per_request:   api limit of Kinesis get_records calls
            batch_limit:               a soft limit of records, returned by this method
            zero_records_return_limit: maximum iterations where no records are returned
            extract_iterations_limit:  the upper bound for the number of calls to get_records in order to
                                       avoid longrunning/infinite extractions

        Returns: List of records from a Kinesis shard

        """

        self.logger.info(
            f"extracting records from Kinesis with params: "
            f"{stream=}, {shard=}, {sequence_number=}, {max_records_per_request=}, {batch_limit=}, "
            f"{zero_records_return_limit=}, {extract_iterations_limit=}"
        )
        records_counter = 0
        zero_records_counter = 0
        extract_iterations = 0

        shard_iterator = self._get_shard_iterator(stream, shard, sequence_number)
        while records_counter < batch_limit and extract_iterations < extract_iterations_limit:
            response = self._get_records(shard_iterator=shard_iterator, limit=max_records_per_request)
            extract_iterations += 1
            milliseconds_behind = response["MillisBehindLatest"]
            self.logger.info(
                f"Extraction in progress ({extract_iterations=}), currently behind {milliseconds_behind} ms "
                f"({milliseconds_behind / 1000 / 60:.2f} minutes), "
                f"records already extracted={records_counter} out of {batch_limit=}, {zero_records_counter=}"
            )
            if response["Records"]:
                for record in response["Records"]:
                    records_counter += 1
                    yield record
            elif milliseconds_behind == 0:
                # no records and milliseconds_behind is zero -> it's likely we reached the end of the stream.
                zero_records_counter += 1
                if zero_records_counter >= zero_records_return_limit:
                    self.logger.info(f"No new records available, stop after {zero_records_counter} retries")
                    return

            shard_iterator = response.get("NextShardIterator", None)
            if shard_iterator is None:
                self.logger.info("The iterator is exhausted, no records to extract")
                return
        self.logger.info("finished the while loop")

# Python Standard Library
from collections import defaultdict
from collections.abc import Callable, Iterable
from datetime import datetime
from functools import cached_property
from typing import Any
from uuid import uuid4

# Baku Dependencies
from baku import exceptions
from baku.handlers.catalog import CatalogHandler
from baku.handlers.storage import StorageHandlerInterface
from baku.handlers.stream import KinesisHandler
from baku.jobs import JobInterface
from baku.jobs.utils import convert_records_to_raw, length_in_bytes


class ExtractKinesisStreamJob(JobInterface):
    type = "extract-kinesis-stream-job"
    schema = {
        "$id": "extract-kinesis-stream-job",
        "properties": {
            "job_type": {
                "const": "ExtractKinesisStreamJob",
                "description": "Job type identifier, must be 'ExtractKinesisStreamJob'",
            },
            "depends_on": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of job names that must complete successfully before this job runs",
            },
            "source": {
                "type": "object",
                "description": "AWS Kinesis stream source configuration",
                "properties": {
                    "type": {
                        "type": "string",
                        "description": "Type of source connection",
                    },
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured Kinesis stream service",
                    },
                },
                "required": ["type", "service_name"],
            },
            "destination": {
                "type": "object",
                "description": "S3 destination configuration for extracted stream data",
                "properties": {
                    "type": {
                        "type": "string",
                        "description": "Type of destination connection",
                    },
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured S3 service",
                    },
                },
                "required": ["type", "service_name"],
            },
            "params": {
                "type": "object",
                "properties": {
                    "shard_batch_size": {
                        "type": "integer",
                        "description": "Maximum records that may be extracted from each shard of the stream",
                    },
                    "zero_records_return_limit": {
                        "type": "integer",
                        "description": "Maximum number of empty list received, after which we assume that there is no messages to consume",
                        "default": 10,
                    },
                    "extract_iterations_limit": {
                        "type": "integer",
                        "description": "Maximum number of get_records requests to kinesis shard",
                        "default": 200,
                    },
                    "partition_attribute": {
                        "type": "string",
                        "description": "Attribute in records to partition by",
                    },
                    "partition_schema": {
                        "type": "string",
                        "enum": ["YYYY/MM/DD/HH", "YYYY/MM/DD", "YYYY/MM"],
                        "description": "How to divide records into partitions",
                    },
                    "folder_name": {
                        "type": "string",
                        "description": "Parent folder in S3 partitions for the pipeline",
                    },
                    "schema": {
                        "type": "string",
                        "description": "Name and version of the serialisation format (e.g. raw/v1)",
                    },
                    "data_level": {
                        "type": "string",
                        "description": "Data sensitivity level",
                    },
                    "compression": {
                        "type": "string",
                        "enum": ["gzip"],
                        "description": "Compression algorithm for output files",
                    },
                    "total_expected_shards_in_stream": {
                        "type": "integer",
                        "description": "Total expected number of shards in the stream for validation",
                    },
                },
                "required": [
                    "shard_batch_size",
                    "partition_attribute",
                    "partition_schema",
                    "folder_name",
                    "schema",
                    "data_level",
                ],
            },
        },
        "required": ["job_type", "depends_on", "source", "destination", "params"],
    }

    """
    Example job configuration

    extract-http-logs:
      job_type: extract-kinesis-stream
      depends_on: []
      source:
        type: service
        service_name: http_requests_stream
      destination:
        type: service
        service_name: baku_s3
      params:
        shard_batch_size: 50000
        zero_records_return_limit: 10
        extract_iterations_limit: 200
        folder_name: http-api-logs
        data_level: level_3
        schema: raw/v1
        partition_attribute: ApproximateArrivalTimestamp
        partition_schema: YYYY/MM/DD/HH
        compression: gzip

    Explanation:
    ------------
    stream_name: http_requests_stream                   -> configured service with the name of the stream to extract
                                                           and list of shards
    shard_batch_size: 50000                             -> maximum records that may be extracted from each shard of the
                                                           stream
    extract_iterations_limit:                           -> the maximum number of get_records requests to kinesis shard
    zero_records_return_limit:                          -> the maximum number of empty list received, after which
                                                           we assume that there is no messages to consume
    partition_attribute: ApproximateArrivalTimestamp    -> attribute in records to partition by
    partition_schema: YYYY/MM/DD/HH                     -> how to divide records into partitions
    folder_name: http_logs                              -> parent folder in S3 partitions for the pipeline
    schema: raw/v1                                      -> name and version of the serialisation format

    """

    def _parse_input(self):
        if len(self.params["params"]) < 1:
            raise exceptions.InvalidArgumentError("ExtractKinesisStream job requires at least one input param.")

        self.shard_batch_size = int(self.params["params"]["shard_batch_size"])
        self.zero_records_return_limit = int(self.params["params"].get("zero_records_return_limit", 10))
        self.extract_iterations_limit = int(self.params["params"].get("extract_iterations_limit", 200))
        self.max_records_per_request = 10000
        if self.shard_batch_size < self.max_records_per_request:
            self.max_records_per_request = self.shard_batch_size

        self.partition_attribute = str(self.params["params"]["partition_attribute"])
        self.partition_schema = str(self.params["params"]["partition_schema"])

        self.folder_name = self.params["params"]["folder_name"]
        self.schema = self.params["params"]["schema"]
        self.data_level = self.params["params"]["data_level"]
        self.compression = self.params["params"].get("compression")
        self.total_expected_shards_in_stream = self.params["params"].get("total_expected_shards_in_stream")

        self.stream_service = self.params["source"]["service_name"]
        self.stream_name = self.env_config["services"][self.stream_service].get("name")
        self.stream_region = self.env_config["services"][self.stream_service].get("aws_region")
        self.stream_endpoint = self.env_config["services"][self.stream_service].get("endpoint_url", None)

        self.shards = self.env_config["services"][self.stream_service].get("shards")
        if not isinstance(self.shards, list):
            raise exceptions.InvalidArgumentError(
                "Shards parameter must be a list of strings specifying shards to extract data from"
            )
        self.baku_s3 = self.params["destination"]["service_name"]
        self.batch_id = str(uuid4())

    @cached_property
    def catalog_handler(self) -> CatalogHandler:
        return CatalogHandler(
            self.env_config,
            self.metadata_handler,
            self.pipeline_name,
            self.pipeline_id,
            self.pipeline_lock_key,
            self.name,
            self.id,
        )

    @cached_property
    def kinesis_handler(self) -> KinesisHandler:
        return KinesisHandler(self.stream_region, self.stream_endpoint, logger=self.logger)

    @cached_property
    def destination_handler(self) -> StorageHandlerInterface:
        handler = self.secrets_handler.get_service(self.baku_s3, self.env_config, mode="write")
        assert isinstance(handler, StorageHandlerInterface)
        return handler

    def _run(self):
        """TODO: before each step consider checking if lock is still valid"""
        # Verify the stream and specified shards exist
        ks_config_is_valid = self._verify_stream(self.kinesis_handler)
        if not ks_config_is_valid:
            raise exceptions.InvalidArgumentError("Stream and shard configuration check failed")
        else:
            self.logger.debug(f"Kinesis stream job configuration is valid: {ks_config_is_valid}")

        for shard in self.shards:
            self.logger.info(f"iterating over shards, current shard: {shard}")
            last_sequence_number = self.catalog_handler.read_last_kinesis_sequence_number(self.stream_name, shard)
            self.logger.info(f"{last_sequence_number=}")
            records = self.kinesis_handler.get_records(
                stream=self.stream_name,
                shard=shard,
                sequence_number=last_sequence_number[0],
                batch_limit=self.shard_batch_size,
                max_records_per_request=self.max_records_per_request,
                zero_records_return_limit=self.zero_records_return_limit,
                extract_iterations_limit=self.extract_iterations_limit,
            )
            partitioned_records = partition_records(
                records=records,
                partition_schema=self.partition_schema,
                partition_attribute=self.partition_attribute,
                serializer=convert_to_length_delimited_record_v2,
                shard_id=shard,
            )
            self.logger.info(f"partitioned_records cnt: {len(partitioned_records.keys())}")
            if len(partitioned_records.keys()) > 0:
                common_partition_path = (
                    f"{self.destination_handler.default_prefix}/{self.folder_name}/"
                    f"{self.data_level}/{self.schema}/{self.stream_name}/{shard}"
                )

                output_files = write_batch_to_s3(
                    batch_id=self.batch_id,
                    storage_handler=self.destination_handler,
                    partition_parent_path=common_partition_path,
                    partitioned_records=partitioned_records,
                    catalog_handler=self.catalog_handler,
                    stream_name=self.stream_name,
                    shard_id=shard,
                    data_level=self.data_level,
                    schema=self.schema,
                    compression=self.compression,
                )
                self.logger.info(f"Wrote file(s) to S3 and catalog: {', '.join(output_files)}")
            else:
                self.logger.info(
                    f"No new records for stream: {self.stream_name},shard: "
                    f"{shard}, checked after SN: {last_sequence_number}"
                )

    def _verify_stream(self, kinesis_handler: KinesisHandler) -> bool:
        """
        Check stream is ACTIVE and contains the shards specified in the pipeline
        """
        stream_description = kinesis_handler.describe_stream(self.stream_name)

        if stream_description["StreamStatus"] != "ACTIVE":
            self.logger.warning("Stream is not in active state")
            return False

        available_shards = set(shard["ShardId"] for shard in stream_description["Shards"])
        shards_missing_from_config = available_shards - set(self.shards)
        shards_missing_from_stream = set(self.shards) - available_shards

        if shards_missing_from_stream:
            self.logger.warning(
                f"Some shards provided in the config are missing in the stream: {shards_missing_from_stream}"
            )
            return False

        # only applies for non-parallel pipelines where expected shard count is not specified
        if len(shards_missing_from_config) > 0 and self.total_expected_shards_in_stream is None:
            self.logger.warning(f"Found shard(s) missing from configuration: {shards_missing_from_config}")
            return False

        # softer shard check for partitioned pipelines
        # checks whether Kinesis shards are still equal to the expected ones
        if (
            self.total_expected_shards_in_stream is not None
            and len(stream_description["Shards"]) != self.total_expected_shards_in_stream
        ):
            self.logger.warning(
                f"We got {len(available_shards)} shards in Kinesis which differs from what we expect based "
                f"on the pipeline's total_expected_shards_in_stream parameter: {self.total_expected_shards_in_stream}"
            )
            return False

        return True


def write_batch_to_s3(
    batch_id: str,
    storage_handler: StorageHandlerInterface,
    partition_parent_path: str,
    partitioned_records: defaultdict[Any, dict[str, list]],
    catalog_handler: CatalogHandler,
    stream_name: str,
    shard_id: str,
    data_level: str,
    schema: str,
    compression: str | None,
) -> list[str]:
    compression_extensions = {"gzip": ".gz"}

    file_extension = "raw"
    if compression:
        file_extension = file_extension + compression_extensions[compression.lower()]

    file_metadata = []
    for partition in partitioned_records.keys():
        min_sequence_num = partitioned_records[partition]["min_sequence_number"]
        max_sequence_num = partitioned_records[partition]["max_sequence_number"]
        num_records = len(partitioned_records[partition]["records"])
        file_path = f"{partition_parent_path}/{partition}/{min_sequence_num}_{max_sequence_num}.{file_extension}"
        output_data = convert_records_to_raw(partitioned_records[partition]["records"])

        # TODO: currently assumes file does not exist - should check
        # TODO: for catalog conversion this needs to be changed to a function passed to the catalog handler
        with storage_handler.open(uri=f"s3://{storage_handler.bucket_name}/{file_path}", mode="wb") as fout:
            fout.write(output_data)

        kinesis_metadata = {
            "catalog_type": "Kinesis",
            "stream_name": stream_name,
            "shard_id": shard_id,
            "min_sequence_num": min_sequence_num,
            "max_sequence_num": max_sequence_num,
            # TODO: rename this variable name to match everywhere
            "num_records": num_records,
        }

        s3_metadata = {
            "catalog_type": "S3",
            "bucket": storage_handler.bucket_name,
            "file_path": file_path,
            "data_level": data_level,
            "batch_id": batch_id,
            "metadata": {"schema": schema, "num_records": num_records},
        }

        # write catalog entry here
        catalog_handler.write_catalog_entry(
            source_metadata=kinesis_metadata,
            source_ids=None,
            destination_metadata=s3_metadata,
            check_pipeline_lock=True,
        )

        file_metadata.append(file_path)
    return file_metadata


def convert_to_length_delimited_record_v2(
    shard_id: str, partition_key: str, sequence_number: str, data: bytes
) -> bytes:
    """
    V2 format
    +-------------------------+--------------------------+
    | value                   |           size           |
    +-------------------------+--------------------------+
    | shard_id_length         |                4 bytes   |
    | shard_id                |        shard_id_length   |
    | partition_key_length    |                4 bytes   |
    | partition_key           |   partition_key_length   |
    | sequence_number_length  |                4 bytes   |
    | sequence_number         | sequence_number_length   |
    | message_length          |                8 bytes   |
    | message                 |         message_length   |
    +-------------------------+--------------------------+
    """
    shard_id_bytes = shard_id.encode("utf_8")
    partition_key_bytes = partition_key.encode("utf_8")
    sequence_number_bytes = sequence_number.encode("utf_8")
    return (
        length_in_bytes(shard_id_bytes, n_bytes=4)
        + shard_id_bytes
        + length_in_bytes(partition_key_bytes, n_bytes=4)
        + partition_key_bytes
        + length_in_bytes(sequence_number_bytes, n_bytes=4)
        + sequence_number_bytes
        + length_in_bytes(data, n_bytes=8)
        + data  # data blob is already bytes
    )


def get_partition_keys(row: dict, format_string: str, attribute: str) -> str:
    if type(row[attribute]) is not datetime:
        raise exceptions.NotImplementedError(f"Partition format: {format_string} only implemented for datetime")
    return f"{row[attribute]:{format_string}}"


def partition_records(
    records: Iterable[dict],
    partition_schema: str,
    partition_attribute: str,
    shard_id: str,
    serializer: Callable[[str, str, str, bytes], bytes],  # convert to raw schema
) -> defaultdict[Any, dict[str, list]]:
    """split records by partition key"""
    datetime_partition_mapping = {
        "YYYY/MM/DD/HH": "%Y/%m/%d/%H",  # hour
        "YYYY/MM/DD": "%Y/%m/%d",  # day
        "YYYY/MM": "%Y/%m",  # month
    }
    try:
        partition_format_string = datetime_partition_mapping[partition_schema]
    except Exception as err:
        raise NotImplementedError(
            f"Only partition key mapping {datetime_partition_mapping} for datetime is implemented. "
            f"Got {partition_schema} for attribute {partition_attribute}"
        ) from err

    records_by_partition_key = defaultdict(
        lambda: {"records": [], "min_sequence_number": None, "max_sequence_number": None}
    )
    for record in records:
        partition_key = get_partition_keys(
            row=record, format_string=partition_format_string, attribute=partition_attribute
        )
        # convert each record to the binary format
        records_by_partition_key[partition_key]["records"].append(
            serializer(shard_id, record["PartitionKey"], record["SequenceNumber"], record["Data"])
        )

        if not records_by_partition_key[partition_key]["min_sequence_number"]:
            records_by_partition_key[partition_key]["min_sequence_number"] = record["SequenceNumber"]
        else:
            if record["SequenceNumber"] < records_by_partition_key[partition_key]["min_sequence_number"]:
                records_by_partition_key[partition_key]["min_sequence_number"] = record["SequenceNumber"]

        if not records_by_partition_key[partition_key]["max_sequence_number"]:
            records_by_partition_key[partition_key]["max_sequence_number"] = record["SequenceNumber"]
        else:
            if record["SequenceNumber"] > records_by_partition_key[partition_key]["max_sequence_number"]:
                records_by_partition_key[partition_key]["max_sequence_number"] = record["SequenceNumber"]

    return records_by_partition_key

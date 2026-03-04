# Python Standard Library
import pathlib
from collections import defaultdict
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime
from uuid import uuid4

# Third Party Dependencies
from confluent_kafka import Message, TopicPartition

# Baku Dependencies
from baku.exceptions import NotImplementedError
from baku.handlers.catalog import CatalogHandler
from baku.handlers.storage import AWSS3Handler
from baku.handlers.stream import KafkaHandler
from baku.jobs import JobInterface
from baku.jobs.utils import RawFileKafkaFormat, length_in_bytes
from baku.utils import retry
from baku.utils.buffers.stream_buffer import StreamBuffer


class ExtractKafkaTopicJob(JobInterface):
    """
    Extracts messages from kafka topic and save them to destination storage

    Example job configuration:
    --------------------------
      extract-kafka-topic-job:
        job_type: ExtractKafkaTopicJob
        depends_on: []
        source:
          type: service
          service_name: n26_service_name_kafka         -> 1
          topic: n26_kafka_topic                       -> 2
        destination:
          type: service
          service_name: baku_s3_streams                -> 3
        params:
          group_id: baku                               -> 4
          group_instance_id: baku                      -> 5
          batch_size: 10                               -> 6
          poll_timeout: 3                              -> 7
          starting_offset: latest                      -> 8
          schema: raw/v1                               -> 9
          data_level: level_3
          data_partition_attribute: timestamp          -> 10
          data_partition_schema: YYYY/MM/DD/HH         -> 11
          compression: gzip

    Explanation:
    ------------
    1. Configured kafka service with brokers
    2. Topic name in the kafka cluster
    3. Configured storage service
    4. [Optional] Consumer group name
    5. [Optional] Consumer group.instance.id - Need for static membership
    6. Maximum message that may be extracted within one pipeline run
    7. [Optional] Polling message timeout
    8. [Optional] Default strategy to read on first assigment to topic:
            - (default) latest - read from latest message
            - earliest - read from the beginning
    9. Name and version of the serialisation format
    10. [Optional] Attribute in messages to partition by. Currently only Enum["timestamp","key"] is supported.
        All messages will be placed in the one file if not provided.
    11. [Requires "data_partition_attribute"] How to divide records into partitions:
        for "timestamp": files will be divided into based on the message.timestamp() value
                         with respect to one of timestamp format: "YYYY/MM/DD/HH", "YYYY/MM/DD", "YYYY/MM"
        for "key": files will be divided into based on the message.key() value
    """

    type = "extract-kafka-topic-job"

    # file related parameter
    OUTPUT_FILE_EXTENSION = "raw"
    SUPPORTED_COMPRESSION_EXTENSIONS = {"gzip": ".gz", "bzip2": ".bz2"}

    DATETIME_PARTITION_MAPPING = {
        "YYYY/MM/DD/HH": "%Y/%m/%d/%H",
        "YYYY/MM/DD": "%Y/%m/%d",
        "YYYY/MM": "%Y/%m",
    }

    schema = {
        "$id": type,
        "properties": {
            "job_type": {
                "const": "ExtractKafkaTopicJob",
                "description": "Job type identifier, must be 'ExtractKafkaTopicJob'",
            },
            "depends_on": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of job names that must complete successfully before this job runs",
            },
            "source": {
                "type": "object",
                "description": "Kafka source configuration",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured source service",
                    },
                    "topic": {
                        "type": "string",
                        "description": "Kafka topic name to extract messages from",
                    },
                },
                "required": ["service_name", "topic"],
            },
            "destination": {
                "type": "object",
                "description": "Destination storage configuration for extracted messages",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured destination service",
                    },
                },
                "required": ["service_name"],
            },
            "params": {
                "type": "object",
                "properties": {
                    "group_id": {
                        "type": "string",
                        "description": "Kafka consumer group ID for tracking message offsets",
                    },
                    "group_instance_id": {
                        "type": "string",
                        "description": "Static consumer group instance ID for persistent membership",
                    },
                    "batch_size": {
                        "type": "integer",
                        "description": "Maximum number of messages to extract in a single pipeline run",
                    },
                    "poll_timeout": {
                        "type": "integer",
                        "description": "Timeout in seconds for polling messages from Kafka",
                    },
                    "starting_offset": {
                        "type": "string",
                        "enum": ["earliest", "latest"],
                        "description": "Initial offset position on first topic assignment: 'earliest' starts from beginning, 'latest' starts from most recent messages",
                    },
                    "data_level": {
                        "type": "string",
                        "description": "Data classification level for storage organization (e.g., 'level_3')",
                    },
                    "data_partition_attribute": {
                        "type": "string",
                        "enum": ["timestamp", "key"],
                        "description": "Attribute to partition messages by: 'timestamp' uses message timestamp, 'key' uses message key",
                    },
                    "compression": {
                        "type": "string",
                        "description": "Compression format to apply to output files (e.g., 'gzip', 'bzip2')",
                    },
                },
                "required": [
                    "batch_size",
                    "data_level",
                ],
                "if": {"properties": {"data_partition_attribute": {"const": "timestamp"}}},
                "then": {
                    "properties": {
                        "data_partition_schema": {
                            "enum": list(DATETIME_PARTITION_MAPPING.keys()),
                            "description": "Timestamp-based partitioning schema: 'YYYY/MM/DD/HH' for hourly, 'YYYY/MM/DD' for daily, 'YYYY/MM' for monthly",
                        },
                    },
                    "required": ["data_partition_schema"],
                },
            },
        },
        "required": ["job_type"],
    }

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        # Consumer attribute placeholders
        self._group_id = None
        self._group_instance_id = None

        # Current offset is a structure that helps to monitor current offset
        self._current_offset: defaultdict[str, defaultdict] | None = None

        # Handlers placeholders
        self._s3_handler: AWSS3Handler | None = None
        self._kafka_handler: KafkaHandler | None = None
        self._catalog_handler: CatalogHandler | None = None

        # Kafka messages may be distributed between different files based on the data partitioning
        # strategy (see `data_partition_attribute`) or MAX number of messages per file / max file size in bytes.
        # Each output file is populated by only one buffer. All buffers are stored in the instance attribute
        # `self.buffers`. As soon as one buffer reaches the maximum message/size limit per file,
        # another buffer is added to the stack, so that the following messages will be sent to a new buffer instance
        #
        # Example:
        #   self.buffers = {
        #       'path/to/data/partition/event_name_1/': [StreamBuffer1 (full), StreamBuffer2],
        #       'path/to/data/partition/event_name_2/': [StreamBuffer3],
        #       'path/to/data/partition/event_name_3/': [StreamBuffer4],
        #   }

        self.buffers = defaultdict(lambda: [])

    def _parse_input(self) -> None:
        # Consumer settings
        self.service_name = self.params["source"]["service_name"]
        self.bootstrap_servers = self.env_config["services"][self.service_name].get("bootstrap_servers", None)
        self.topic_name = self.params["source"]["topic"]

        self.group_id = self.params["params"].get("group_id")
        self.group_instance_id = self.params["params"].get("group_instance_id")

        self.batch_size = int(self.params["params"]["batch_size"])
        self.poll_timeout = self.params["params"].get("poll_timeout")
        self.polling_period = self.params["params"].get("polling_period")
        self.starting_offset = self.params["params"].get("starting_offset")

        # File settings
        self.data_level = self.params["params"]["data_level"]

        self.data_partition_attribute = self.params["params"].get("data_partition_attribute")
        self.data_partition_schema = self.params["params"].get("data_partition_schema")
        if self.data_partition_schema is not None:
            self.datatime_format = self.DATETIME_PARTITION_MAPPING[self.data_partition_schema.upper()]

        self.schema = self.params["params"]["schema"]
        self.compression = self.params["params"].get("compression")
        if self.compression is not None:
            self.OUTPUT_FILE_EXTENSION += self.SUPPORTED_COMPRESSION_EXTENSIONS[self.compression.lower()]

        # Services settings
        self.baku_s3_name = self.params["destination"]["service_name"]

    @property
    def catalog_handler(self) -> CatalogHandler:
        if self._catalog_handler is None:
            self._catalog_handler = CatalogHandler(
                self.env_config,
                self.metadata_handler,
                self.pipeline_name,
                self.pipeline_id,
                self.pipeline_lock_key,
                self.name,
                self.id,
            )
        return self._catalog_handler

    @property
    def kafka_handler(self) -> KafkaHandler:
        if self._kafka_handler is None:
            self._kafka_handler = self.secrets_handler.get_service(self.service_name, self.env_config)
            assert isinstance(self._kafka_handler, KafkaHandler)
            self._kafka_handler.group_id = self.group_id
            self._kafka_handler.group_instance_id = self.group_instance_id
            self._kafka_handler.auto_offset_reset = self.starting_offset
        return self._kafka_handler

    @property
    def current_offset(self) -> defaultdict[str, defaultdict]:
        # Current offset is a structure that helps to monitor current offset
        if self._current_offset is None:
            self._current_offset = defaultdict(
                lambda: defaultdict(lambda: self.kafka_handler.consumer_default_offset_value)
            )
        return self._current_offset

    @property
    def s3_handler(self) -> AWSS3Handler:
        if self._s3_handler is None:
            self._s3_handler = self.secrets_handler.get_service(self.baku_s3_name, self.env_config, mode="write")
        assert isinstance(self._s3_handler, AWSS3Handler)
        return self._s3_handler

    @contextmanager
    def subscribe(self) -> Generator[None]:
        """
        This method subscribes Consumer on a topic and if the consumer's offset differs from the offset in catalog
        then it invokes moves consumer to position equal to offsets from catalog
        """
        self.logger.info(f"{self.kafka_handler} is subscribing on {self.topic_name}")
        self.kafka_handler.subscribe(self.topic_name)
        catalog_offsets_result = self.catalog_handler.get_last_kafka_committed_partition_offset(
            topic=self.topic_name,
            group_id=self.group_id,
        )
        try:
            if catalog_offsets_result is not None:
                catalog_offsets = catalog_offsets_result[0]
                # in order to consume a next message from any partition we need to increment last stored offsets
                for tp_dict in catalog_offsets:
                    self.current_offset[tp_dict["topic"]][tp_dict["partition"]] = tp_dict["offset"]
                    if tp_dict["offset"] > 0:
                        tp_dict["offset"] += 1

                if not self.is_catalog_offset_eq_cluster_offset(catalog_offsets):
                    self.logger.info(
                        f"{self.kafka_handler} is re-assigning on {self.topic_name} "
                        f"with following offsets: {catalog_offsets}"
                    )
                    self.kafka_handler.consumer.poll()  # Dummy poll because of lazy subscribe
                    self.kafka_handler.seek(catalog_offsets)
            yield
        finally:
            self.kafka_handler.close()
            self.logger.info(f"{self.kafka_handler} finishes consumption from {self.topic_name}")

    def is_catalog_offset_eq_cluster_offset(self, catalog_offsets: list[dict]) -> bool:
        """
        This method compares offsets stored in catalog and in kafka cluster.
        If there is any missmatch then it returns False otherwise True
        """
        catalog_offsets = sorted(catalog_offsets, key=lambda tp: tp["partition"])
        cluster_offsets = sorted(
            self.kafka_handler.consumer.committed(
                [TopicPartition(topic=tp["topic"], partition=tp["partition"]) for tp in catalog_offsets]
            ),
            key=lambda tp: tp.partition,
        )
        for catalog_tp, cluster_tp in zip(catalog_offsets, cluster_offsets, strict=True):
            # Check if Baku catalog offset == Kafka offset
            # [corner case] Kafka may return offset=-1001 for assigned TopicPartition if a consumer never extracted
            #               messages from this partition.
            #               For us any offset <= 0 are the same and shouldn't lead to re-assigning on partitions.

            if catalog_tp["offset"] != cluster_tp.offset and (catalog_tp["offset"] > 0 or cluster_tp.offset > 0):
                return False
        return True

    def get_destination_folder(self, message: Message) -> str:
        """
        This method returns a filepath for destination file based on partition attribute
        """
        data_partition_folder = ""
        if self.data_partition_attribute is not None:
            if self.data_partition_attribute == "timestamp":
                # Message.timestamp() returns Tuple[int, int]. First INT stands for timestamp type
                # and second stands for timestamp itself in Unix time format
                data_partition_folder = (
                    f"{datetime.fromtimestamp(message.timestamp()[-1] / 1000):{self.datatime_format}}"
                )
            elif self.data_partition_attribute == "key":
                data_partition_folder = (message.key() or b"").decode()
            else:
                raise NotImplementedError(
                    f"data_partition_attribute='{self.data_partition_schema}' "
                    f"is not supported in {self.__class__.__name__}"
                )

        return str(
            pathlib.Path(self.s3_handler.bucket_name).joinpath(
                self.s3_handler.default_prefix,
                self.pipeline_name,
                self.data_level,
                self.schema,
                message.topic(),
                data_partition_folder,
            )
        )

    def get_buffer(self, message: Message) -> StreamBuffer:
        """
        This method returns a stream buffer according to data partitioning logic
        """
        destination_folder = self.get_destination_folder(message)
        # If there is no corresponding buffer in the stack or the size limit of the last available buffer
        # has been reached, then a new one should be added
        if not self.buffers[destination_folder] or self.buffers[destination_folder][-1].total_limit_reached():
            self.buffers[destination_folder].append(
                StreamBuffer(
                    stream_instance=self.s3_handler.open(
                        uri=f"s3://{destination_folder}/{uuid4()}.{self.OUTPUT_FILE_EXTENSION}", mode="wb"
                    ),
                    batch_messages_count_limit=50_000,
                    batch_size_limit=256 * 1024,  # 256 KB
                    total_messages_count_limit=10_000_000,
                    total_size_limit=20 * 1024**2,  # 10 MB
                )
            )
        return self.buffers[destination_folder][-1]

    def send_to_buffer(self, message: Message) -> StreamBuffer:
        """
        This method finds a corresponding buffer for provided message and then add the message to it
        """
        return self.get_buffer(message).add(self.convert_to_length_delimited_message(message))

    def write_batch_to_s3(self, messages: Generator) -> list[str]:
        """
        This method writes encoded messages to the raw files on s3 bucket
        """
        for message in messages:
            self.send_to_buffer(message)
            self.current_offset[message.topic()][message.partition()] = message.offset()

        total_num_messages = sum(sum(b.total_messages_count for b in bs) for bs in self.buffers.values())
        self.logger.info(f"Total messages consumed: {total_num_messages}")
        current_assignment = self.get_current_offsets()

        # In order to implement a 1:Many relationship we need define a source_ids
        source_ids = None
        for _partition_folder, buffers in self.buffers.items():
            for buffer in buffers:
                # write num messages to the end of file and then close stream
                buffer.add(
                    buffer.total_messages_count.to_bytes(
                        RawFileKafkaFormat.FOOTER_LENGTH, RawFileKafkaFormat.BYTEORDER
                    ),
                    update_buffer_metrics=False,  # skip update metrics so that messages count doesn't increase
                ).flush(force=True).close()

                # write catalog entry here
                _, source_ids, _ = self.catalog_handler.write_catalog_entry(
                    source_metadata={
                        "catalog_type": "Kafka",
                        "entity_type": "consumer",
                        "entity_id": self.group_id,
                        "topic": self.topic_name,
                        "partition_offset": current_assignment,
                        "num_records": total_num_messages,
                    },
                    source_ids=source_ids,
                    destination_metadata={
                        "catalog_type": "S3",
                        "bucket": self.s3_handler.bucket_name,
                        "file_path": buffer.stream_instance.filename,
                        "data_level": self.data_level,
                        "batch_id": uuid4(),
                        "metadata": {"schema": self.schema, "num_records": buffer.total_messages_count},
                    },
                    check_pipeline_lock=True,
                )
        return list(buffer.stream_instance.filename for buffers in self.buffers.values() for buffer in buffers)

    @retry()
    def _run(self) -> None:
        with self.subscribe():
            messages = self.kafka_handler.poll(
                batch_size=self.batch_size, poll_timeout=self.poll_timeout, polling_period=self.polling_period
            )
            output_files = self.write_batch_to_s3(messages)
            if output_files:
                self.logger.info(f"Wrote file(s) to S3 and catalog: {', '.join(output_files)}")
            else:
                self.logger.info("There are no files written to S3 and catalog")

    @staticmethod
    def convert_to_length_delimited_message(message: Message) -> bytes:
        """
        This method encode kafka messages into series of bytes according to RawFileKafkaFormat definition
        """
        encoded_partition_id = message.partition().to_bytes(
            RawFileKafkaFormat.PARTITION_ID_BYTES_LENGTH, RawFileKafkaFormat.BYTEORDER
        )
        encoded_offset = message.offset().to_bytes(RawFileKafkaFormat.OFFSET_BYTES_LENGTH, RawFileKafkaFormat.BYTEORDER)
        timestamp_type, timestamp_value = message.timestamp()
        encoded_timestamp_type = timestamp_type.to_bytes(
            RawFileKafkaFormat.TIMESTAMP_TYPE_BYTES_LENGTH, RawFileKafkaFormat.BYTEORDER
        )
        encoded_timestamp_value = timestamp_value.to_bytes(
            RawFileKafkaFormat.TIMESTAMP_VALUE_BYTES_LENGTH, RawFileKafkaFormat.BYTEORDER
        )
        key = message.key() or b""
        value = message.value() or b""

        # TODO add headers if needed. Problem: headers have nested structure: like List[Tuple[Any, Any]]
        return (
            encoded_partition_id
            + encoded_offset
            + encoded_timestamp_type
            + encoded_timestamp_value
            + length_in_bytes(
                key, n_bytes=RawFileKafkaFormat.KEY_LENGTH_BYTES_LENGTH, byteorder=RawFileKafkaFormat.BYTEORDER
            )
            + key
            + length_in_bytes(
                value, n_bytes=RawFileKafkaFormat.VALUE_LENGTH_BYTES_LENGTH, byteorder=RawFileKafkaFormat.BYTEORDER
            )
            + value
        )

    def get_current_offsets(self) -> list[dict]:
        # It might happen that consumer was assigned on N topics+partitions,
        # but it received messages on from half of them. So in this case we need to check current assigment in order not
        # to write wrong assigment to catalog
        for tp in self.kafka_handler.consumer.assignment():
            self.current_offset[tp.topic][tp.partition]

        return [
            {"topic": topic_name, "partition": partition, "offset": offset}
            for topic_name, msg_meta in self.current_offset.items()
            for partition, offset in msg_meta.items()
        ]

    @property
    def group_id(self) -> str | None:
        return self._group_id

    @group_id.setter
    def group_id(self, value: str | None) -> None:
        if value is None:
            value = f"baku-{self.pipeline_name}"
        self._group_id = value

    @property
    def group_instance_id(self) -> str | None:
        return self._group_instance_id

    @group_instance_id.setter
    def group_instance_id(self, value: str | None) -> None:
        if value is None:
            value = f"{self.group_id}-consumer-1"
        self._group_instance_id = value

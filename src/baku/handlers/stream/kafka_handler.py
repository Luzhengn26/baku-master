"""Kafka Handler to consume messages from Kafka Cluster."""

# Python Standard Library
import logging
import time
from collections.abc import Generator
from concurrent.futures import Future
from typing import Any

# Third Party Dependencies
from confluent_kafka import OFFSET_BEGINNING, OFFSET_END, Consumer, KafkaException, Message, Producer, TopicPartition
from confluent_kafka.admin import AdminClient, NewTopic


class KafkaHandler:
    """
    This handler combines kafka a consumer, producer and admin APIs all together and provides a high-level api
    to interact with kafka cluster

    Params:
    bootstrap_servers: str - bootstrap servers urls
    [Optional] group_id: str - consumer group id
    [Optional] auto_offset_reset: str - enum[latest, earliest]
    [Optional] producer_client_id: str - producer id for Kafka Producer API
    [Optional] admin_client_id: str - producer id for Kafka Admin API
    """

    driver = "KafkaHandler"

    DEFAULT_OPERATION_TIMEOUT = 5

    # Default Producer parameters
    PRODUCER_BUFFER_QUEUE_MSGS = 1000000
    PRODUCER_BUFFER_QUEUE_TIMEOUT_MS = 50
    PRODUCER_BATCH_NUM_MSGS = 50

    # Default Consumer parameters
    CONSUMER_SESSION_TIMEOUT_MS = 1 * 40 * 1_000  # heartbeat thread
    CONSUMER_MAX_POLL_INTERVAL_MS = 1 * 60 * 1_000  # processing thread
    CONSUMER_ENABLE_AUTO_COMMIT = True
    CONSUMER_DEFAULT_GROUP_ID = "baku"
    CONSUMER_DEFAULT_GROUP_INSTANCE_ID = "baku-consumer-1"
    CONSUMER_DEFAULT_AUTO_OFFSET_RESET = "latest"
    CONSUMER_DEFAULT_POLL_TIMEOUT = 60  # 1 minutes
    CONSUMER_DEFAULT_POLLING_PERIOD = 10 * 60  # 10 minutes
    CONSUMER_DEFAULT_POLL_RETRY = 5

    # Default Producer parameters
    PRODUCER_DEFAULT_CLIENT_ID = "baku"

    # Default Admin parameters
    ADMIN_DEFAULT_CLIENT_ID = "baku"

    def __init__(self, bootstrap_servers: str, **kwargs):
        self.bootstrap_servers = bootstrap_servers

        # Get security parameters (for live cluster)
        self.security_protocol = kwargs.get("security_protocol")
        self.certfile_location = kwargs.get("certfile_location")
        self.keyfile_location = kwargs.get("keyfile_location")

        # Kafka Consumer parameters
        self._consumer = None
        self.consumer_conf = None
        self.group_id = None
        self.group_instance_id = None
        self.auto_offset_reset = None

        # Kafka Producer parameters
        self._producer = None
        self.producer_conf = None
        self.producer_client_id = kwargs.get("producer_client_id") or self.PRODUCER_DEFAULT_CLIENT_ID

        # Kafka Admin parameters
        self._admin = None
        self.admin_conf = None
        self.admin_client_id = kwargs.get("admin_client_id") or self.ADMIN_DEFAULT_CLIENT_ID

        # logger instance
        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(logging.INFO)
        self.logger.addHandler(logging.StreamHandler())

    def __repr__(self):
        _repr = self.__class__.__name__
        if self._consumer is not None:
            consumer_repr = (
                f"Consumer(group.id={self.consumer_conf['group.id']},"
                f"group.instance.id={self.consumer_conf['group.instance.id']})"
            )
            _repr = f"{_repr}. {consumer_repr}"
        if self._producer is not None:
            producer_repr = f"Producer(client.id={self.producer_conf['client.id']})"
            _repr = f"{_repr}. {producer_repr}"
        if self._admin is not None:
            admin_repr = f"Admin(client.id={self.admin_conf['client.id']})"
            _repr = f"{_repr}. {admin_repr}"
        return _repr

    @staticmethod
    def coalesce(actual_value, default_value) -> Any:
        """
        Returns default value if actual value is None
        """
        if actual_value is None:
            return default_value
        return actual_value

    @property
    def consumer(self):
        """Initialize consumer client."""
        if self._consumer is None:
            self.group_id = self.group_id or self.CONSUMER_DEFAULT_GROUP_ID
            self.group_instance_id = self.group_instance_id or self.CONSUMER_DEFAULT_GROUP_INSTANCE_ID
            self.auto_offset_reset = self.auto_offset_reset or self.CONSUMER_DEFAULT_AUTO_OFFSET_RESET
            self.consumer_conf = {
                "bootstrap.servers": self.bootstrap_servers,
                "group.id": self.group_id,
                "group.instance.id": self.group_instance_id,
                "session.timeout.ms": self.CONSUMER_SESSION_TIMEOUT_MS,
                "max.poll.interval.ms": self.CONSUMER_MAX_POLL_INTERVAL_MS,
                "enable.auto.commit": self.CONSUMER_ENABLE_AUTO_COMMIT,
                "default.topic.config": {"auto.offset.reset": self.auto_offset_reset},
            }

            # ref: https://github.com/confluentinc/librdkafka/blob/master/CONFIGURATION.md
            if self.security_protocol:
                self.consumer_conf["security.protocol"] = self.security_protocol
                self.consumer_conf["ssl.certificate.location"] = self.certfile_location
                self.consumer_conf["ssl.key.location"] = self.keyfile_location

            self._consumer = Consumer(self.consumer_conf, logger=self.logger)
        return self._consumer

    def subscribe(self, topic: str):
        """Subscribes on topic and allow Kafka assign partitions and offset by itself
        More details: https://docs.confluent.io/platform/current/clients/confluent-kafka-python/html/index.html
                      confluent_kafka.Consumer.subscribe
        """
        return self.consumer.subscribe([topic], on_assign=self.topic_on_assign)

    def topic_on_assign(self, consumer, partitions):
        for p in partitions:
            self.logger.info(
                "%s is assigned to %s, partition %s, offset: %s",
                consumer.memberid(),
                p.topic,
                p.partition,
                p.offset,
            )

    def seek(self, assignments: list[dict]):
        """Set consume position for partition to offset."""
        # assignments should look like: [{"topic": "n26", "partition": 0, "offset": 20}, { ... }]
        try:
            for value in assignments:
                self.consumer.seek(
                    TopicPartition(topic=value["topic"], partition=value["partition"], offset=value["offset"])
                )
        except KafkaException as exc:
            raise KafkaException(
                f"Failed to set a consume position for partition to offset due to reason: {exc.args[0].str()}"
            ) from exc

    def poll(
        self,
        batch_size: int,
        poll_timeout: int | None = 60,
        polling_period: int | None = 10 * 60,
    ) -> Generator[Message]:
        """Consume batch of messages."""
        poll_timeout = self.coalesce(poll_timeout, self.CONSUMER_DEFAULT_POLL_TIMEOUT)
        polling_period = self.coalesce(polling_period, self.CONSUMER_DEFAULT_POLLING_PERIOD)

        # initiate polling start time and record counter
        start_time = time.time()
        record_counter = 0
        while (record_counter < batch_size) and (time.time() - start_time < polling_period):
            try:
                message = self.consumer.poll(timeout=poll_timeout)
            except RuntimeError as exc:
                raise RuntimeError("Check if consumer is closed") from exc
            except KafkaException as exc:
                raise KafkaException(f"Operation failed due to reason: {exc.args[0].str()}") from exc

            if message is not None:
                if message.error():
                    raise KafkaException(f"Consumed message contains error: {message.error()}")
                else:
                    record_counter += 1
                    yield message
        return

    @property
    def consumer_default_offset_value(self) -> int:
        if self.auto_offset_reset == "earliest":
            return OFFSET_BEGINNING
        return OFFSET_END

    def commit_offsets(self, message: Message | None = None):
        """Commit a message to cluster."""
        try:
            if message is None:
                return self.consumer.commit(asynchronous=False)
            return self.consumer.commit(message, asynchronous=False)
        except KafkaException as exc:
            raise KafkaException(f"Failed to commit to the cluster due to reason: {exc.args[0].str()}") from exc

    def close(self) -> None:
        """Closes consumer connection to Kafka"""
        if self._consumer is not None:
            self.consumer.close()

    @property
    def producer(self):
        """Initialize producer client."""
        if self._producer is None:
            self.producer_conf = {
                "bootstrap.servers": self.bootstrap_servers,
                "client.id": self.producer_client_id,
                "queue.buffering.max.messages": self.PRODUCER_BUFFER_QUEUE_MSGS,
                "queue.buffering.max.ms": self.PRODUCER_BUFFER_QUEUE_TIMEOUT_MS,
                "batch.num.messages": self.PRODUCER_BATCH_NUM_MSGS,
                "default.topic.config": {"acks": "all"},
            }
            self._producer = Producer(self.producer_conf, logger=self.logger)
        return self._producer

    def produce(self, topic: str, value: str | bytes, key: str | None = None):
        """Produce set of messages to cluster."""
        try:
            self.producer.produce(topic, key=key, value=value)
        except BufferError:
            self.logger.info("Buffer full, waiting for free space on the queue")
            self.producer.poll(10)
            self.producer.produce(topic, key=key, value=value)

    def flush(self):
        """Return messages still in queue."""
        return self.producer.flush(timeout=self.DEFAULT_OPERATION_TIMEOUT)

    @property
    def admin(self):
        """Initialize consumer client."""
        if self._admin is None:
            self.admin_conf = {
                "bootstrap.servers": self.bootstrap_servers,
                "client.id": self.admin_client_id,
            }
            self._admin = AdminClient(self.admin_conf)
        return self._admin

    def create_topic(
        self, topic_name: str, num_partitions: int = 3, num_replicas: int = 1, asynchronously: bool = False
    ) -> None | dict[str, Future]:
        """Create new topics."""
        try:
            topic = NewTopic(topic_name, num_partitions, num_replicas)
            futures_map = self.admin.create_topics([topic], operation_timeout=self.DEFAULT_OPERATION_TIMEOUT)
            if asynchronously:
                return futures_map
            self.logger.info("Topic '%s' is created", topic_name)
            return futures_map[topic_name].result()
        except KafkaException as exc:
            raise KafkaException(f"Failed to create topic: {topic_name}.") from exc

    def delete_topic(
        self, topic_name: str, if_exist: bool = True, asynchronously: bool = False
    ) -> None | dict[str, Future]:
        """Delete existing topics."""
        try:
            if if_exist and topic_name not in self.admin.list_topics().topics.keys():
                return
            futures_map = self.admin.delete_topics([topic_name], operation_timeout=self.DEFAULT_OPERATION_TIMEOUT)
            if asynchronously:
                return futures_map
            self.logger.info("Topic '%s' is marked to delete", topic_name)
            return futures_map[topic_name].result()
        except KafkaException as exc:
            raise KafkaException(f"Failed to delete topic {topic_name}.") from exc

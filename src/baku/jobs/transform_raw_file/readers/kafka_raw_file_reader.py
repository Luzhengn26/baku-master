# Python Standard Library
from collections.abc import Callable, Collection, Generator

# Baku Dependencies
from baku.handlers.storage.storage_handler_interface import StorageHandlerInterface
from baku.jobs.utils import RawFileKafkaFormat


def read(
    file_uri: str,
    storage_handler: StorageHandlerInterface,
    decoder: Callable,
    batch_id: str,
    fields: Collection[str] = (),
    **kwargs,
) -> Generator[tuple[dict, float]]:
    """
    This function creates a generator that returns decoded kafka messages from RawFileKafkaFormat-like file
    """
    with storage_handler.open(uri=file_uri, mode="rb") as file_in:
        for decoded_message in RawFileKafkaFormat(file_in).read_file_by_messages():
            msg_dict, run_time = decoder(decoded_message["_kafka_value"], fields=fields)
            decoded_message.pop("_kafka_value")
            decoded_message.update({**msg_dict, "batch_id": batch_id})
            yield decoded_message, run_time

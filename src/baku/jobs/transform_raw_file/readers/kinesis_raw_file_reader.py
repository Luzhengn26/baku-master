# Python Standard Library
from collections.abc import Callable

# Baku Dependencies
from baku.handlers.storage.storage_handler_interface import StorageHandlerInterface
from baku.utils import utils


def read(
    file_uri: str,
    storage_handler: StorageHandlerInterface,
    decoder: Callable,
    batch_id: str,
    fields: list[str] | None = None,
    **input_config,
):
    for msg in _read_raw_file(file_uri, storage_handler):
        msg_dict, run_time = decoder(msg[3], fields=fields)
        msg_dict.update({"shard_id": msg[0], "partition_key": msg[1], "sequence_number": msg[2], "batch_id": batch_id})

        yield msg_dict, run_time


def _read_raw_file(file_uri: str, storage_handler: StorageHandlerInterface):
    with storage_handler.open(uri=file_uri, mode="rb") as file_in:
        number_of_messages = utils.int_from_bytes(file_in.read(8))
        yield from _read_chunks_of_raw_format(file_in, number_of_messages)


def _read_chunks_of_raw_format(file_handler, n_total_messages):
    """Returns an array of attributes for each record found in the raw file.

    Contains: [ShardID, PartitionKey, SeqNum, DataBlob]
    Example:

        [
            'shardId-000000000006',
            '28ebe41f-dbed-45d7-8880-4340f5ade7638',
            '49616276499087981871523082571048617780594643969933049954',
            '<data blob>'
        ]
    """
    # Make sure to skip the file header
    if file_handler.tell() < 8:
        file_handler.seek(8, 0)
    byte_spec = [4, 4, 4, 8]  # shard, partition, seq num, data blob
    for _ in range(n_total_messages):
        decoded_message = []
        for spec in byte_spec:
            n_chars_next_value = utils.int_from_bytes(file_handler.read(spec))
            data = file_handler.read(n_chars_next_value)
            if spec == 4:
                data = data.decode("utf_8")
            decoded_message.append(data)
        yield decoded_message

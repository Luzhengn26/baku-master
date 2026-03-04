# Python Standard Library
from collections.abc import Callable

# Third Party Dependencies
from avro.datafile import DataFileReader
from avro.io import DatumReader

# Baku Dependencies
from baku.handlers.storage.storage_handler_interface import StorageHandlerInterface


def read(file_uri: str, storage_handler: StorageHandlerInterface, decoder: Callable, batch_id: str, **input_config):

    with storage_handler.open(file_uri, mode="rb") as file:
        reader = DataFileReader(file, DatumReader())
        for record in reader:
            decoded, run_time = decoder(record)
            decoded["batch_id"] = batch_id
            yield decoded, run_time

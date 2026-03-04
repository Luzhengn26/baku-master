"""
Initially this is added for the VSS-115 report processing
Intentionally putting more of the parsing code into the decoder so it can be re-used for other text files
"""

# Python Standard Library
from collections.abc import Callable

# Baku Dependencies
from baku.handlers.storage.storage_handler_interface import StorageHandlerInterface


def read(
    file_uri: str,
    storage_handler: StorageHandlerInterface,
    decoder: Callable,  # example in kinesis: this is the part that converts the protobufs to rows
    batch_id: str,
    **input_config,
):
    # this should take a text file and read it
    # the decoder will be responsible for transforming the file to valid rows
    # text files we have processed so far involve multiple reports per file
    # TODO: how to add the runtime properly
    encoding = input_config.get("encoding", "utf8")
    with storage_handler.open(file_uri, encoding=encoding, mode="r") as file:
        output = decoder(file.read())
        for record in output:
            record["batch_id"] = batch_id
            yield record, 0  # <- FIXME

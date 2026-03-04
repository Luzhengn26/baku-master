# Python Standard Library
from collections.abc import Callable

# Baku Dependencies
from baku.handlers.storage.storage_handler_interface import StorageHandlerInterface


def read(
    file_uri: str,
    storage_handler: StorageHandlerInterface,
    decoder: Callable,
    batch_id: str,
    header: bool = False,
    fields: list[str] | None = None,
    **input_config,
):
    # no encoding is used for mode="rb"
    with storage_handler.open(file_uri, mode="rb") as file:
        if header:
            if fields:
                next(file)
            else:
                fields = next(file).strip().split(input_config["delimiter"])

        for line in file:
            record, run_time = decoder(line, fields=fields)
            record["batch_id"] = batch_id

            yield record, run_time

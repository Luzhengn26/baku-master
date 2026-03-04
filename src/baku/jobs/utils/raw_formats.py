# Python Standard Library
from collections.abc import Generator
from os import SEEK_END, SEEK_SET
from typing import BinaryIO

# Baku Dependencies
from baku.utils import utils


class RawFileKafkaFormat:
    """
    RawFileKafkaFormat - is a custom format which allow us to save any type of records from
    kafka into one file.

    File structure:

    name: some_extracted_messages_by_baku.raw.gz
    +-------------------------+--------------------------+
    |                      message 1                     |   <<< (2) Start reading messages --+
    +-------------------------+--------------------------+                                    |
    |                      message 2                     |                                    |
    +-------------------------+--------------------------+                                    |
    |                      .........                     |                                    |
    +-------------------------+--------------------------+                                    |
    |                      message N                     |                                    |
    +-------------------------+--------------------------+                                    |
    |     NUMBER OF MESSAGES encoded into 8 bytes        |    >>> (1) Read footer first ------+
    +-------------------------+--------------------------+


    Message structure inside file:

    +-----------------------------------------------------+
    | Encoded message                                     |
    |   +---------------------+------------------------+  |
    |   | partition_id::int   |               3 bytes  |  |
    |   | offset::int         |               8 bytes  |  |
    |   | timestamp_type::int |               1 byte   |  |
    |   | timestamp::int      |               6 bytes  |  |
    |   | key_length::int     |               4 bytes  |  |
    |   | key::string         |      key_length bytes  |  |
    |   | value_length::int   |               8 bytes  |  |
    |   | value::bytes        |    value_length bytes  |  |
    |   +---------------------+------------------------+  |
    |                                                     |
    +-----------------------------------------------------+

    1. max partition_id - 200.000 partitions per cluster is a general recommendation = 3 bytes
    2. max offset - 64-bit value = 8 bytes
    3. timestamp_type is enum[1,2,3] = 1 bytes
    4. timestamp is a Unix timestamp = 6 bytes

    """

    # File parameters
    BYTEORDER = "big"
    FOOTER_LENGTH = 8

    # Message parameters
    PARTITION_ID_BYTES_LENGTH = 3
    OFFSET_BYTES_LENGTH = 8
    TIMESTAMP_TYPE_BYTES_LENGTH = 1
    TIMESTAMP_VALUE_BYTES_LENGTH = 6
    KEY_LENGTH_BYTES_LENGTH = 4
    VALUE_LENGTH_BYTES_LENGTH = 8

    # Bytes spec
    BYTE_SPEC = {
        "_kafka_partition_id": {
            "fixed_length": True,
            "length": PARTITION_ID_BYTES_LENGTH,
        },
        "_kafka_offset": {
            "fixed_length": True,
            "length": OFFSET_BYTES_LENGTH,
        },
        "_kafka_timestamp_type": {
            "fixed_length": True,
            "length": TIMESTAMP_TYPE_BYTES_LENGTH,
        },
        "_kafka_timestamp": {
            "fixed_length": True,
            "length": TIMESTAMP_VALUE_BYTES_LENGTH,
        },
        "_kafka_key": {"length": KEY_LENGTH_BYTES_LENGTH, "is_meta": True},
        "_kafka_value": {"length": VALUE_LENGTH_BYTES_LENGTH},
    }

    def __init__(self, io_reader: BinaryIO):
        self.io_reader = io_reader

    def read_file_by_messages(self) -> Generator[dict]:
        """
        This method reads raw file returns each message from file as a dictionary
        """
        # Move position of file descriptor to the end of file and read number of messages
        self.io_reader.seek(-self.FOOTER_LENGTH, SEEK_END)
        number_of_messages = utils.int_from_bytes(self.io_reader.read(self.FOOTER_LENGTH), byteorder=self.BYTEORDER)
        # Move position of file descriptor back to the beginning
        self.io_reader.seek(0, SEEK_SET)
        for _ in range(number_of_messages):
            decoded_message = {}
            for message_part_name, message_part_spec in self.BYTE_SPEC.items():
                if message_part_spec.get("fixed_length", False):
                    # In current implementation of this RawFormat only INTEGER-like values have fixed length
                    message_part = utils.int_from_bytes(
                        self.io_reader.read(message_part_spec["length"]), byteorder=self.BYTEORDER
                    )
                else:
                    n_chars_next_value = utils.int_from_bytes(
                        self.io_reader.read(message_part_spec["length"]), byteorder=self.BYTEORDER
                    )
                    message_part = self.io_reader.read(n_chars_next_value)
                    if message_part_spec.get("is_meta"):
                        message_part = message_part.decode("utf_8")
                decoded_message[message_part_name] = message_part
            yield decoded_message

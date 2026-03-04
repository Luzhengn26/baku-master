# Python Standard Library
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any


class StreamBuffer:
    """Accumulates messages as bytes in batches and flushes them if one of the conditions is reached.

    It can be configured to flush the content to the destination based
    on a time, size or count limit.

    Parameters:
        stream_instance: stream-like object
        batch_size_limit: int  - batch max size in bytes
        batch_messages_count_limit: int: max amount of messages in a batch
        batch_time_limit: timedelta - max time between first and last entries in the batch
        total_size_limit: int - max size (bytes) in a destination file
        total_messages_count_limit: int - max amount of messages in a destination file
        on_flush: Callable - call-back to invoke on flush method
        auto_flush: bool - flag that indicates whether a method flushes batches automatically or not
    """

    def __init__(
        self,
        stream_instance: Any,
        batch_size_limit: int | None = None,
        batch_messages_count_limit: int | None = None,
        batch_time_limit: timedelta | None = None,
        total_size_limit: int | None = None,
        total_messages_count_limit: int | None = None,
        on_flush: Callable | None = None,
        auto_flush: bool = True,
    ):
        self.stream_instance = stream_instance
        self.batch_size_limit = batch_size_limit
        self.batch_messages_limit = batch_messages_count_limit
        self.batch_time_limit = batch_time_limit
        self.total_size_limit = total_size_limit
        self.total_messages_count_limit = total_messages_count_limit
        self.on_flush = on_flush
        if self.on_flush is None:
            self.on_flush = self.stream_instance.write

        self.auto_flush = auto_flush

        # Default parameters
        self.current_batch_content = b""
        self.current_batch_size = 0
        self.current_batch_messages_count = 0
        self.current_batch_started_at = None
        self.total_messages_size = 0
        self.total_messages_count = 0

    def update_metrics(self, encoded_message: bytes) -> None:
        """
        Updates batch and total metrics
        """
        self.current_batch_size += len(encoded_message)
        self.total_messages_size += len(encoded_message)
        self.current_batch_messages_count += 1
        self.total_messages_count += 1
        if self.current_batch_started_at is None:
            self.current_batch_started_at = datetime.utcnow()

    def flush(self, force: bool = False) -> "StreamBuffer":
        """
        Sends the accumulated content to the on_flush callback, resets the batch state of the buffer
        """
        if force or self.can_flush():
            self.on_flush(self.current_batch_content)
            self._reset()
        return self

    def _reset(self) -> None:
        """
        Set default values for a batch metrics
        """
        self.current_batch_content = b""
        self.current_batch_size = 0
        self.current_batch_messages_count = 0
        self.current_batch_started_at = None

    def close(self) -> None:
        """
        Explicitly closes the stream instance
        """
        self.stream_instance.close()

    def total_limit_reached(self) -> bool:
        """
        Checks whether total size or total messages limits have been reached
        """
        if self.total_size_limit is not None and self.total_messages_size >= self.total_size_limit:
            return True

        if self.total_messages_count_limit is not None and self.total_messages_count >= self.total_messages_count_limit:
            return True

        return False

    def can_flush(self) -> bool:
        """
        Checks whether the batch can be flushed or not
        """
        if not self.current_batch_content:
            return False

        if self.batch_messages_limit is not None and self.current_batch_messages_count >= self.batch_messages_limit:
            return True

        if self.batch_size_limit is not None and self.current_batch_size >= self.batch_size_limit:
            return True

        if self.current_batch_started_at is not None and self.batch_time_limit is not None:
            elapsed_time = datetime.utcnow() - self.current_batch_started_at
            if elapsed_time >= self.batch_time_limit:
                return True

        if self.total_limit_reached():
            return True

        return False

    def add(self, encoded_message: bytes, update_buffer_metrics: bool = True) -> "StreamBuffer":
        """
        Append the new message to the buffers' content, increment metrics and flush
        the content to the output file if it can be flushed.
        """

        self.current_batch_content += encoded_message

        # skipping updating metrics when writing a footer with meta info
        if update_buffer_metrics:
            self.update_metrics(encoded_message)

        if self.auto_flush:
            self.flush()
        return self

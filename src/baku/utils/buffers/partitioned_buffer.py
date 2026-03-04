# Python Standard Library
import sys
from collections.abc import Callable
from datetime import timedelta
from typing import Any

# Baku Dependencies
from baku import exceptions

from .row_buffer import RowBuffer


class PartitionedBuffer:
    """Stores a list row buffers and act as a proxy to flush the content of each buffer.

    It can be configured to flush the dependent buffers based on a
    global threshold for the size limit.
    """

    def __init__(
        self,
        size_limit: int | None = None,
        partition_time_limit: timedelta | None = None,
        partition_size_limit: int | None = None,
        partition_count_limit: int | None = None,
        auto_flush: bool = True,
    ):
        self.buffers = {}
        self.results = {}
        self.size_limit = size_limit
        self.partition_time_limit = partition_time_limit
        self.partition_size_limit = partition_size_limit
        self.partition_count_limit = partition_count_limit

        self.size = 0
        self.auto_flush = auto_flush
        self.on_flush = lambda *args, **kwargs: None
        self._reset()

    def add(self, partition_key: str, row: Any):
        """Add item to the correct buffer."""
        if not self.has_key(partition_key):
            raise exceptions.BakuError(f"Partition {partition_key} is not setup yet.")

        _buffer = self.buffers.get(partition_key)["instance"]
        _buffer.add(row)
        self.size += sys.getsizeof(row)

        if self.auto_flush:
            self.flush()

    def can_flush(self) -> bool:
        if self.size and self.size >= self.size_limit:
            return True

        return False

    def flush(self, force: bool = False):
        """Call flush in all dependent buffers, accumulate the results and check if
        should force a second flush based on the size limit.
        """
        for partition_key, _buffer in self.buffers.items():
            if (force and _buffer["instance"].content) or _buffer["instance"].can_flush():
                result = _buffer["instance"].flush()
                self._append_result(partition_key, result)

        # Reset metrics and force flush the largest/longest buffer in case it still necessary.
        self._reset()
        if self.can_flush():
            partition_key, largest = sorted(self.buffers.items(), key=lambda _buffer: _buffer[1]["instance"].size)[-1]
            result = largest["instance"].flush()
            self._append_result(partition_key, result)
            self._reset()

        return self.results

    def has_key(self, partition_key):
        return partition_key in self.buffers

    def setup_partition(self, partition_key: str, on_flush: Callable):
        self.buffers.update(
            {
                partition_key: {
                    "instance": RowBuffer(
                        time_limit=self.partition_time_limit,
                        size_limit=self.partition_size_limit,
                        count_limit=self.partition_count_limit,
                        auto_flush=False,
                    ),
                    "files": [],
                }
            }
        )

        self.buffers[partition_key]["instance"].on_flush = on_flush

    def _reset(self):
        """Reset the state based on metrics of dependent buffers."""
        self.size = 0

        for _, buffer in self.buffers.items():
            self.size += buffer["instance"].size

    def _append_result(self, partition_key: str, result: dict | None = None):
        if result:
            if partition_key in self.results:
                self.results[partition_key] += [result]
            else:
                self.results.update({partition_key: [result]})

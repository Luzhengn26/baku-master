# Python Standard Library
import sys
from datetime import UTC, datetime, timedelta
from typing import Any


class RowBuffer:
    """Stores a list of rows and flushs the content if one of the conditions is reached.

    It can be configured to flush the content to the destination based
    on a time, size or count limit.
    """

    def __init__(
        self,
        time_limit: timedelta | None = None,
        size_limit: int | None = None,
        count_limit: int | None = None,
        auto_flush: bool = True,
    ):
        self.time_limit = time_limit
        self.size_limit = size_limit
        self.count_limit = count_limit
        self.auto_flush = auto_flush
        self.on_flush = lambda *args, **kwargs: None
        self._reset()

    def add(self, row: Any):
        """Append the new row to the buffer, increment metrics and flush
        the content to the output if can be flushed.
        """
        self.content += [row]
        self.count += 1
        self.size += sys.getsizeof(row)
        if not self.started_at:
            self.started_at = datetime.now(UTC)

        if self.auto_flush and self.can_flush():
            self.flush()

    def flush(self):
        """Sends the accumulated content to the on_flush callback,
        resets the state of the buffer and
        return the metrics and callback results.
        """
        metrics = {
            "count": self.count,
            "size": self.size,
        }

        if self.content:
            results = self.on_flush(self.content)
            if results:
                metrics.update(results)

            self._reset()

        return metrics

    def can_flush(self) -> bool:
        if not self.content:
            return False

        if self.count and self.count >= self.count_limit:
            return True

        if self.size and self.size >= self.size_limit:
            return True

        if self.started_at and self.time_limit:
            elapsed_time = datetime.now(UTC) - self.started_at
            if elapsed_time and elapsed_time >= self.time_limit:
                return True

        return False

    def _reset(self):
        self.content = []
        self.started_at = None
        self.size = 0
        self.count = 0

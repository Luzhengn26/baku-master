# Python Standard Library
import sys
from datetime import timedelta

# Baku Dependencies
from baku.utils import PartitionedBuffer


def test_flush_by_total_size(int_inf):
    partitioned_buffer = PartitionedBuffer(
        size_limit=1,
        partition_time_limit=timedelta(minutes=120),
        partition_size_limit=int_inf,
        partition_count_limit=int_inf,
        auto_flush=True,
    )
    partitioned_buffer.setup_partition("foo", on_flush=lambda *args: {"result": "flushed"})
    row = "record_flushed_by_total_size"
    partitioned_buffer.add("foo", row)

    assert partitioned_buffer.results == {"foo": [{"count": 1, "size": sys.getsizeof(row), "result": "flushed"}]}


def test_flush_by_partition_size(int_inf):
    partitioned_buffer = PartitionedBuffer(
        size_limit=int_inf,
        partition_time_limit=timedelta(minutes=120),
        partition_size_limit=1,
        partition_count_limit=int_inf,
        auto_flush=True,
    )
    partitioned_buffer.setup_partition("foo", on_flush=lambda *args: {"result": "flushed"})
    row = "record_flushed_by_partition_size"
    partitioned_buffer.add("foo", row)

    assert partitioned_buffer.results == {"foo": [{"count": 1, "size": sys.getsizeof(row), "result": "flushed"}]}


def test_flush_by_partition_count(int_inf):
    partitioned_buffer = PartitionedBuffer(
        size_limit=int_inf,
        partition_time_limit=timedelta(minutes=120),
        partition_size_limit=int_inf,
        partition_count_limit=1,
        auto_flush=True,
    )
    partitioned_buffer.setup_partition("foo", on_flush=lambda *args: {"result": "flushed"})
    row = "record_flushed_by_partition_size"
    partitioned_buffer.add("foo", row)

    assert partitioned_buffer.results == {"foo": [{"count": 1, "size": sys.getsizeof(row), "result": "flushed"}]}


def test_flush_by_partition_elapsed_time(int_inf):
    partitioned_buffer = PartitionedBuffer(
        size_limit=int_inf,
        partition_time_limit=timedelta(microseconds=1),
        partition_size_limit=int_inf,
        partition_count_limit=int_inf,
        auto_flush=True,
    )
    partitioned_buffer.setup_partition("foo", on_flush=lambda *args: {"result": "flushed"})
    row = "record_flushed_by_partition_elapsed_time"
    partitioned_buffer.add("foo", row)

    assert partitioned_buffer.results == {"foo": [{"count": 1, "size": sys.getsizeof(row), "result": "flushed"}]}


def test_flush_partition_without_content(int_inf):
    partitioned_buffer = PartitionedBuffer(
        size_limit=int_inf,
        partition_time_limit=timedelta(microseconds=1),
        partition_size_limit=int_inf,
        partition_count_limit=int_inf,
        auto_flush=True,
    )
    partitioned_buffer.setup_partition("foo", on_flush=lambda *args: {"result": "flushed"})

    # Even if the flush is forced it shouldn't flush anything nor add
    # the partition to the results.
    partitioned_buffer.flush(force=True)
    assert partitioned_buffer.results == {}

# Python Standard Library
import sys
from datetime import timedelta

# Baku Dependencies
from baku.utils import RowBuffer


def test_flush_by_count_limit(int_inf):
    row_buffer = RowBuffer(
        time_limit=timedelta(minutes=120),
        size_limit=int_inf,
        count_limit=1,
        auto_flush=False,
    )
    row = "test_flush_by_count_limit"
    row_buffer.on_flush = lambda *args: {"result": row}
    row_buffer.add(row)

    assert row_buffer.flush() == {"count": 1, "result": row, "size": sys.getsizeof(row)}


def test_flush_by_size_limit(int_inf):
    row_buffer = RowBuffer(
        time_limit=timedelta(minutes=120),
        size_limit=1,
        count_limit=int_inf,
        auto_flush=False,
    )
    row = "test_flush_by_size_limit"
    row_buffer.on_flush = lambda *args: {"result": row}
    row_buffer.add(row)

    assert row_buffer.flush() == {"count": 1, "result": row, "size": sys.getsizeof(row)}


def test_flush_by_time_limit(int_inf):
    row_buffer = RowBuffer(
        time_limit=timedelta(microseconds=1),
        size_limit=int_inf,
        count_limit=int_inf,
        auto_flush=False,
    )
    row = "test_flush_by_time_limit"
    row_buffer.on_flush = lambda *args: {"result": row}
    row_buffer.add(row)

    assert row_buffer.flush() == {"count": 1, "result": row, "size": sys.getsizeof(row)}


def test_flush_without_content(int_inf):
    row_buffer = RowBuffer(
        time_limit=timedelta(microseconds=1),
        size_limit=int_inf,
        count_limit=int_inf,
        auto_flush=False,
    )
    row_buffer.on_flush = lambda *args: {"result": "test_flush_without_content"}

    assert row_buffer.can_flush() is False
    assert row_buffer.flush() == {"count": 0, "size": 0}

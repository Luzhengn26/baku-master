# Python Standard Library
import datetime

# Third Party Dependencies
import psycopg2
import psycopg2.extras
import pytest


@pytest.mark.parametrize(
    "test_cases",
    [
        {
            "source_latency": datetime.datetime.now(),
            "fetch_start": datetime.datetime(year=2020, month=2, day=1),
            "expected_result": [
                "auditing_partitions.audit_log_dml_2020_02_01",
                "auditing_partitions.audit_log_dml_2020_02_02",
                "auditing_partitions.audit_log_dml_2020_02_03",
            ],
        },
        # Test the boundary from audit_log_dml_2020_03_30 -> audit_log_dml_2020_03_31
        # We should not start processing partitions until source latency is in that partition
        {
            "source_latency": datetime.datetime(year=2020, month=3, day=30, hour=23, minute=58, second=0),
            "fetch_start": datetime.datetime(year=2020, month=3, day=30),
            "expected_result": ["auditing_partitions.audit_log_dml_2020_03_30"],
        },
        {
            "source_latency": datetime.datetime(year=2020, month=3, day=31, hour=0, minute=0, second=0),
            "fetch_start": datetime.datetime(year=2020, month=3, day=30, hour=0, minute=0, second=0),
            "expected_result": [
                "auditing_partitions.audit_log_dml_2020_03_30",
                "auditing_partitions.audit_log_dml_2020_03_31",
            ],
            "partition_limit": 2,
        },
    ],
)
def test_fetch_available_partitions(postgres_extract_job, write_source_db_data, test_cases):
    postgres_extract_job._parse_input()  # re-init with new batch parameters
    postgres_extract_job.source_connection = postgres_extract_job._get_source_handler().connect()
    postgres_extract_job.source_cursor = postgres_extract_job.source_connection.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )
    partitions = postgres_extract_job.fetch_available_audit_partitions(
        partition_start_date=test_cases["fetch_start"], source_latency=test_cases["source_latency"]
    )
    expected_partitions = test_cases["expected_result"]
    assert partitions == expected_partitions

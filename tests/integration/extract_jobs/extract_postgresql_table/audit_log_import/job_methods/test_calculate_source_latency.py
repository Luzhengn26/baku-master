# Python Standard Library
from datetime import UTC, datetime, timedelta

# Third Party Dependencies
import psycopg2.extras
import pytest


@pytest.mark.parametrize(
    "test_cases",
    [
        {
            "name": "rev_timestamp",
            "type": "timestamptz",
            "result": lambda ts: ts.astimezone(UTC),
            "schema": "auditing",
            "table": "audit_log_dml",
        },
    ],
)
def test_calculate_source_latency(postgres_extract_job, test_cases, write_source_db_data):

    postgres_extract_job.input_params["source_latency_column"] = test_cases["name"]
    postgres_extract_job.input_params["source_latency_column_type"] = test_cases["type"]
    postgres_extract_job.input_params["source_schema_name"] = test_cases["schema"]
    postgres_extract_job.input_params["source_table_name"] = test_cases["table"]
    postgres_extract_job._parse_input()  # re-init with new batch parameters
    latency_amount = (
        postgres_extract_job.input_params["source_latency_interval_seconds"]
        + postgres_extract_job.SOURCE_LATENCY_ADDITIONAL_BUFFER
    )
    expected_src_latency_lower = datetime.now() - timedelta(seconds=(latency_amount + 10))
    # don't expect the test to take longer than 2 seconds
    expected_src_latency_upper = expected_src_latency_lower + timedelta(seconds=20)

    postgres_extract_job.source_connection = postgres_extract_job._get_source_handler().connect()
    postgres_extract_job.source_cursor = postgres_extract_job.source_connection.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )
    source_latency = postgres_extract_job._calculate_source_latency()
    assert source_latency >= (test_cases["result"](expected_src_latency_lower))
    assert source_latency <= test_cases["result"](expected_src_latency_upper)

# Third Party Dependencies
import pytest
from dateutil import parser
from freezegun import freeze_time


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "expected_fetch_start": parser.parse("2020-01-01T00:00:00+00:00"),
            "now": parser.parse("2020-01-01T12:00:00+00:00"),
            "expected_fetch_end": parser.parse("2020-01-01T11:50:00+00:00"),
            "source_latency": 600,
        },
        {
            "expected_fetch_start": parser.parse("2020-01-01T00:00:00+00:00"),
            "now": parser.parse("2020-01-01T12:00:00+00:00"),
            "expected_fetch_end": parser.parse("2020-01-01T11:00:00+00:00"),
            "source_latency": 3600,
        },
        {
            "expected_fetch_start": parser.parse("2010-01-01T00:00:00+00:00"),
            "now": parser.parse("2020-01-01T12:00:00+00:00"),
            "expected_fetch_end": parser.parse("2011-01-01T00:00:00+00:00"),
            "source_latency": 3600,
        },
    ],
)
def test_get_extraction_window(mocker, extract_salesforce_table_job, catalog_handler, test_set):
    mocker.patch.object(
        catalog_handler,
        "read_last_fetch_end_value",
        return_value=[test_set["expected_fetch_start"], "dummy"],
    )

    with freeze_time(test_set["now"]):
        fetch_start, fetch_end = extract_salesforce_table_job.get_extraction_window(
            catalog_handler=catalog_handler,
            source_table_name="table",
            default_fetch_start=parser.parse("1970-01-01T00:00:00+00:00"),
            source_latency_interval_seconds=test_set["source_latency"],
        )

    assert fetch_start == test_set["expected_fetch_start"]
    assert fetch_end == test_set["expected_fetch_end"]

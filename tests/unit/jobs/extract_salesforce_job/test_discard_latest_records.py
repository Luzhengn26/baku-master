# Third Party Dependencies
import pytest
from dateutil import parser

# Baku Dependencies
from baku.exceptions import BakuError, NoQualifyingRecordsFound


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "extracted_data": [
                ("Keep this record", "2020-01-01T00:00:00+00:00"),
                ("Remove this record", "2025-01-01T00:00:00+00:00"),
            ],
            "fetch_column": "SystemModstamp",
            "source_columns": ["column", "SystemModstamp"],
            "expected_data": [
                ("Keep this record", "2020-01-01T00:00:00+00:00"),
            ],
            "expected_new_fetch_end": parser.parse("2025-01-01T00:00:00+00:00"),
        },
        {
            "extracted_data": [
                ("Keep this record", "2020-01-01T00:00:00+00:00"),
                ("Keep this record", "2021-01-01T00:00:00+00:00"),
                ("Keep this record", "2022-01-01T00:00:00+00:00"),
                ("Remove this record", "2025-01-01T00:00:00+00:00"),
            ],
            "fetch_column": "SystemModstamp",
            "source_columns": ["column", "SystemModstamp"],
            "expected_data": [
                ("Keep this record", "2020-01-01T00:00:00+00:00"),
                ("Keep this record", "2021-01-01T00:00:00+00:00"),
                ("Keep this record", "2022-01-01T00:00:00+00:00"),
            ],
            "expected_new_fetch_end": parser.parse("2025-01-01T00:00:00+00:00"),
        },
    ],
)
def test_discard_latest_records(mocker, test_set, extract_salesforce_table_job):
    filtered_data, recent_modified_date = extract_salesforce_table_job._discard_latest_records(
        test_set["extracted_data"], test_set["fetch_column"], test_set["source_columns"]
    )
    assert filtered_data == test_set["expected_data"]
    assert recent_modified_date == test_set["expected_new_fetch_end"]


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "extracted_data": [
                ("Remove this record", "2020-01-01T00:00:00+00:00"),
            ],
            "fetch_column": "SystemModstamp",
            "source_columns": ["column", "SystemModstamp"],
        },
        {
            "extracted_data": [
                ("Remove this record", "2020-01-01T00:00:00+00:00"),
                ("Remove this record", "2020-01-01T00:00:00+00:00"),
            ],
            "fetch_column": "SystemModstamp",
            "source_columns": ["column", "SystemModstamp"],
        },
        {
            "extracted_data": [
                ("Remove this record", "2020-01-01T00:00:00+00:00"),
                ("Remove this record", "2020-01-01T00:00:00+00:00"),
                ("Remove this record", "2020-01-01T00:00:00+00:00"),
                ("Remove this record", "2020-01-01T00:00:00+00:00"),
                ("Remove this record", "2020-01-01T00:00:00+00:00"),
                ("Remove this record", "2020-01-01T00:00:00+00:00"),
                ("Remove this record", "2020-01-01T00:00:00+00:00"),
                ("Remove this record", "2020-01-01T00:00:00+00:00"),
                ("Remove this record", "2020-01-01T00:00:00+00:00"),
                ("Remove this record", "2020-01-01T00:00:00+00:00"),
            ],
            "fetch_column": "SystemModstamp",
            "source_columns": ["column", "SystemModstamp"],
        },
    ],
)
def test_discard_latest_records_raises_NoQualifyingRecordsFound(mocker, test_set, extract_salesforce_table_job):
    with pytest.raises(NoQualifyingRecordsFound):
        extract_salesforce_table_job._discard_latest_records(
            test_set["extracted_data"], test_set["fetch_column"], test_set["source_columns"]
        )


def test_discard_latest_records_raises_BakuError(mocker, extract_salesforce_table_job):
    no_data_extracted = {}

    with pytest.raises(BakuError):
        extract_salesforce_table_job._discard_latest_records(no_data_extracted, "SystemModstamp", "SystemModstamp")

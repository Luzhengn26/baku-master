# Python Standard Library
import uuid
from datetime import datetime

# Third Party Dependencies
import dateutil
import pytest
from freezegun import freeze_time

# Baku Dependencies
from baku.jobs import ExtractQualtricsResponseJob


@pytest.mark.parametrize(
    "latest_api_entry, asserted_output",
    [
        (
            None,
            (
                datetime(2020, 11, 10, 1, 0, 15, tzinfo=dateutil.tz.UTC),
                datetime(2020, 11, 10, 1, 0, 15, tzinfo=dateutil.tz.UTC),
            ),
        ),
        (
            ("2020-11-10T01:00:15Z", 0, "2020-11-09T01:00:15Z"),
            (
                datetime(2020, 11, 10, 1, 0, 15, tzinfo=dateutil.tz.UTC),
                datetime(2020, 11, 10, 1, 0, 15, tzinfo=dateutil.tz.UTC),
            ),
        ),
        (
            ("2020-11-10T01:00:15Z", 0, "2020-11-08T01:00:15Z"),
            (
                datetime(2020, 11, 10, 1, 0, 15, tzinfo=dateutil.tz.UTC),
                datetime(2020, 11, 10, 1, 0, 15, tzinfo=dateutil.tz.UTC),
            ),
        ),
    ],
)
@pytest.mark.parametrize("mock_uuid", [uuid.uuid4()])
@freeze_time("2020-11-10 01:00:15")
def test_time_filter(
    metadata_handler,
    secrets_handler,
    catalog_handler,
    s3_handler,
    qualtrics_handler,
    env_config,
    logger,
    job_params,
    mock_uuid,
    latest_api_entry,
    asserted_output,
    mocker,
):
    job_params["params"]["input"] = {
        "survey_id": "SV_XXXXXXXXXX",
        "timestamp_field_name": "recordedDate",
        "default_start_filter": "2020-11-10T01:00:15",
        "max_batch_hours": 48,
        "error_retry_timeout_in_seconds": 259200,
    }

    job_params["params"]["output"] = {
        "format": "csv",
        "delimiter": ",",
        "quotechar": '"',
        "header": True,
        "encoding": "utf8",
        "data_level": "level_3",
    }

    job = ExtractQualtricsResponseJob(
        name="qualtrics_test",
        pipeline_id=str(uuid.uuid4()),
        pipeline_name="qualtrics_pipeline_test",
        pipeline_lock_key="qualtrics_pipeline_test",
        params=job_params,
        env_config=env_config,
        secrets_handler=secrets_handler,
        metadata_handler=metadata_handler,
        logger=logger,
        pipeline_base_directory="",
        id=None,
    )

    # Override handlers to avoid external calls.
    job._get_catalog_handler = lambda: catalog_handler
    job._get_qualtrics_handler = lambda: qualtrics_handler
    job._get_s3_handler = lambda: s3_handler
    job._get_batch_id = lambda: mock_uuid
    job._write = mocker.Mock()

    job._parse_input()

    catalog_handler.get_latest_api_entry.return_value = latest_api_entry
    assert job._get_time_filters(catalog_handler) == asserted_output

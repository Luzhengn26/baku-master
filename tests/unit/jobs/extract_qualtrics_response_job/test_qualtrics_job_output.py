# Python Standard Library
import uuid
from datetime import datetime
from unittest.mock import call

# Third Party Dependencies
import pytest
import pytz
from freezegun import freeze_time

# Baku Dependencies
from baku.jobs import ExtractQualtricsResponseJob


@pytest.mark.parametrize("mock_uuid", [uuid.uuid4()])
@freeze_time("2020-11-11 01:00:15")
def test_writer(
    metadata_handler,
    secrets_handler,
    catalog_handler,
    s3_handler,
    qualtrics_handler,
    env_config,
    logger,
    job_params,
    mock_uuid,
    mocker,
):
    job_params["params"]["input"] = {
        "survey_id": "SV_XXXXXXXXXX",
        "timestamp_field_name": "recordedDate",
        "default_start_filter": "2020-11-10T01:00:15",
        "max_batch_hours": 24,
        "error_retry_timeout_in_seconds": 0,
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

    catalog_handler.get_latest_api_entry.return_value = None

    job._get_time_filters = mocker.Mock()
    job._get_time_filters.return_value = (
        pytz.utc.localize(datetime.strptime("2020-11-10T01:00:15", "%Y-%m-%dT%H:%M:%S")),
        pytz.utc.localize(datetime.strptime("2020-11-11T01:00:15", "%Y-%m-%dT%H:%M:%S")),
    )

    qualtrics_handler.create_export = mocker.Mock()
    qualtrics_handler.create_export.return_value = {"response_body": {"result": {"progressId": "fake_progress_id"}}}
    qualtrics_handler.download_export = mocker.Mock()
    qualtrics_handler.download_export.return_value = "temp_dir"

    job.run()

    qualtrics_handler.create_export.assert_called_with(
        "SV_XXXXXXXXXX",
        pytz.utc.localize(datetime.strptime("2020-11-10T01:00:15", "%Y-%m-%dT%H:%M:%S")),
        pytz.utc.localize(datetime.strptime("2020-11-11T01:00:15", "%Y-%m-%dT%H:%M:%S")),
    )

    job._write.calls(
        call(
            storage_handler=s3_handler,
            csv_reader=job._parse_survey(qualtrics_handler.get_survey("SV_XXXXXXXXXX")),
            output_file_name="s3://qualtrics_test/baku/qualtrics_pipeline_test/qualtrics_test/level_3/qualtrics.transaction_level.2/2020-11-10/question_fake_progress_id_1604970015_1605056415.csv",
            header=True,
            fields=["question", "batch_id"],
            csv_delimiter=",",
            quotechar='"',
            encoding="utf8",
            batch_id=mock_uuid,
            label="question",
        ),
        call(
            storage_handler=s3_handler,
            csv_reader=job._parse_response_export("temp_dir", "SV_XXXXXXXXXX"),
            output_file_name="s3://qualtrics_test/baku/qualtrics_pipeline_test/qualtrics_test/level_3/qualtrics.transaction_level.2/2020-11-10/response_fake_progress_id_1604970015_1605056415.csv",
            header=True,
            fields=["response", "batch_id"],
            csv_delimiter=",",
            quotechar='"',
            encoding="utf8",
            batch_id=mock_uuid,
            label="response",
        ),
    )

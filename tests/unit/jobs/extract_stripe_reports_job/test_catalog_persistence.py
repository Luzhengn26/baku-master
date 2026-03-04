# Python Standard Library
import uuid
from datetime import datetime

# Third Party Dependencies
import pytest
from freezegun import freeze_time

# Baku Dependencies
from baku.jobs import ExtractStripeReportsJob


@pytest.mark.parametrize("mock_uuid", [uuid.uuid4()])
@freeze_time("2020-11-10 01:00:15")
def test_catalog_persistence(
    metadata_handler,
    secrets_handler,
    catalog_handler,
    s3_handler,
    stripe_handler,
    env_config,
    logger,
    job_params,
    mock_uuid,
    mocker,
):
    job_params["params"]["input"] = {
        "report_type": "card_payments_fees.transaction_level.2",
        "timestamp_field_name": "balance_debited_at",
        "columns": ["balance_debited_at", "name"],
        "start_filter": "2020-06-01T16:00:00",
        "max_batch_hours": 24,
        "error_retry_timeout_in_seconds": 0,
    }

    job = ExtractStripeReportsJob(
        name="stripe_test",
        pipeline_id=str(uuid.uuid4()),
        pipeline_name="stripe_pipeline_test",
        pipeline_lock_key="stripe_pipeline_test",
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
    job._get_stripe_handler = lambda: stripe_handler
    job._get_s3_handler = lambda: s3_handler
    job._get_batch_id = lambda: mock_uuid
    job._write = lambda *args, **kwargs: (datetime.strptime("2020-06-02T06:00:00+00:00", "%Y-%m-%dT%H:%M:%S%z"), 10)

    catalog_handler.get_latest_api_entry.return_value = (None, None, None)

    stripe_handler.read_report = mocker.Mock()
    stripe_handler.read_report.return_value = "file-content"
    stripe_handler.create_report.return_value = {
        "response": {"body": {"id": "1234"}},
        "request": {"parameters": {"interval_end": 1591113600, "interval_start": 1591027201}},
    }
    stripe_handler.fetch_report_status.return_value = {
        "response": {"body": {"status": "succeeded", "result": {"url": "http://test-url.com"}}}
    }

    job.run()

    catalog_handler.write_catalog_entry.assert_called_with(
        check_pipeline_lock=False,
        destination_metadata={
            "batch_id": mock_uuid,
            "bucket": "stripe_test",
            "catalog_type": "S3",
            "data_level": "level_3",
            "file_path": "s3://stripe_test/baku/streams/stripe_pipeline_test/stripe_test/level_3/card_payments_fees.transaction_level.2/2020-11-10/1234_1591027201_1591113600.csv.gz",  # noqa: B950
            "metadata": {"latest_timestamp": "2020-06-02T06:00:00+0000", "num_records": 10},
        },
        source_ids=None,
        source_metadata={
            "catalog_type": "API",
            "metadata": {
                "latest_timestamp": "2020-06-02T06:00:00+0000",
                "num_records": 10,
                "start_filter": "2020-06-01T16:00:01+0000",
                "stop_filter": "2020-06-02T16:00:00+0000",
            },
            "query": None,
            "request_body": None,
            "request_headers": None,
            "response_body": {"result": {"url": "http://test-url.com"}, "status": "succeeded"},
            "response_headers": None,
            "url": None,
        },
    )

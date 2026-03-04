# Python Standard Library
import uuid
from datetime import datetime

# Third Party Dependencies
import pytz
from freezegun import freeze_time

# Baku Dependencies
from baku import state
from baku.jobs import ExtractStripeReportsJob


@freeze_time("2020-11-15 02:00:15")
def test_extract_report(
    metadata_handler,
    secrets_handler,
    catalog_handler,
    s3_handler,
    stripe_handler,
    env_config,
    logger,
    job_params,
):
    job_params["params"]["input"] = {
        "report_type": "card_payments_fees.transaction_level.2",
        "use_connected_account": False,
        "timestamp_field_name": "balance_debited_at",
        "columns": ["balance_debited_at", "name"],
        "start_filter": "2020-11-10T16:00:00",
        "max_batch_hours": 72,
        "error_retry_timeout_in_seconds": 0,
        "exclude_previous_days": 3,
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
    job._get_catalog_handler = lambda *args: catalog_handler
    job._get_stripe_handler = lambda *args: stripe_handler
    job._get_s3_handler = lambda *args: s3_handler

    catalog_handler.get_latest_api_entry.return_value = (None, None, None)
    stripe_handler.create_report.return_value = {"response": {"body": {"id": "1234"}}}
    stripe_handler.fetch_report_status.return_value = {"response": {"body": {"status": "pending"}}}

    job.run()

    # Should generate the report using the correct params
    stripe_handler.create_report.assert_called_with(
        report_type="card_payments_fees.transaction_level.2",
        start=pytz.utc.localize(datetime.strptime("2020-11-10T16:00:01", "%Y-%m-%dT%H:%M:%S")),
        stop=pytz.utc.localize(datetime.strptime("2020-11-12T00:00:00", "%Y-%m-%dT%H:%M:%S")),
        columns=["balance_debited_at", "name"],
        use_connected_account=False,
    )

    # Should try to fetch the report status for 30 times until it gets it.
    stripe_handler.fetch_report_status.assert_called_with(id="1234")
    assert stripe_handler.fetch_report_status.call_count == 30
    assert job.state == state.FAILED

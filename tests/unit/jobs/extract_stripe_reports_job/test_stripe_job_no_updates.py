# Python Standard Library
import uuid

# Third Party Dependencies
from freezegun import freeze_time

# Baku Dependencies
from baku import state
from baku.jobs import ExtractStripeReportsJob


@freeze_time("2020-11-10 02:00:15")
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
        "start_filter": "2020-11-11T16:00:00",
        "max_batch_hours": 24,
        "error_retry_timeout_in_seconds": 1,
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

    job.run()

    # Should NOT generate the report
    stripe_handler.create_report.assert_not_called()

    # Should skip the pipeline
    assert job.state == state.SUCCESS

# Python Standard Library
import uuid
from datetime import datetime, timedelta

# Third Party Dependencies
import pytz
from freezegun import freeze_time

# Baku Dependencies
from baku import state
from baku.jobs import ExtractStripeReportsJob


@freeze_time("2012-11-10 10:00:15")
def test_checkpoint_with_given_start_filter(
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
        "use_connected_account": True,
        "timestamp_field_name": "balance_debited_at",
        "columns": ["balance_debited_at", "name"],
        "start_filter": "2012-11-01T16:00:00",
        "max_batch_hours": 24,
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

    # Mock response from S3 catalog.
    catalog_handler.get_latest_api_entry.return_value = (None, None, None)

    job.run()

    # Should generate the report using the given start_filter
    stripe_handler.create_report.assert_called_with(
        report_type="card_payments_fees.transaction_level.2",
        start=pytz.utc.localize(datetime.strptime("2012-11-01T16:00:01", "%Y-%m-%dT%H:%M:%S")),
        stop=pytz.utc.localize(datetime.strptime("2012-11-02T16:00:00", "%Y-%m-%dT%H:%M:%S")),
        columns=["balance_debited_at", "name"],
        use_connected_account=True,
    )


@freeze_time("2012-11-11 10:00:15")
def test_checkpoint_using_api_catalog(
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
        "use_connected_account": True,
        "timestamp_field_name": "balance_debited_at",
        "columns": ["balance_debited_at", "name"],
        "start_filter": None,
        "max_batch_hours": 24,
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

    # Mock response from S3 catalog.
    catalog_handler.get_latest_api_entry.return_value = ("2012-11-09T06:00:00+00:00", 10, "2012-11-09T06:00:00+00:00")

    job.run()

    # It should call the s3 catalog to fetch the latest checkpoint
    catalog_handler.get_latest_api_entry.assert_called_with(
        "stripe_pipeline_test",
        "stripe_test",
        select="metadata -> 'latest_timestamp', metadata -> 'num_records', metadata -> 'stop_filter'",
    )

    # Should generate the report using the checkpoint from the catalog
    stripe_handler.create_report.assert_called_with(
        report_type="card_payments_fees.transaction_level.2",
        start=pytz.utc.localize(datetime.strptime("2012-11-09T06:00:01", "%Y-%m-%dT%H:%M:%S")),
        stop=pytz.utc.localize(datetime.strptime("2012-11-10T06:00:00", "%Y-%m-%dT%H:%M:%S")),
        columns=["balance_debited_at", "name"],
        use_connected_account=True,
    )


@freeze_time("2012-11-12 10:00:15")
def test_no_checkpoint(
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
        "use_connected_account": True,
        "timestamp_field_name": "balance_debited_at",
        "columns": ["balance_debited_at", "name"],
        "start_filter": None,
        "max_batch_hours": 24,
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

    # If no start_filter was given and nothing is found in S3 catalog,
    # it should use the default checkpoint.
    catalog_handler.get_latest_api_entry.return_value = (None, None, None)

    job.run()

    # It should call the s3 catalog to fetch the latest checkpoint
    catalog_handler.get_latest_api_entry.assert_called_with(
        "stripe_pipeline_test",
        "stripe_test",
        select="metadata -> 'latest_timestamp', metadata -> 'num_records', metadata -> 'stop_filter'",
    )

    stripe_handler.create_report.assert_not_called()
    assert job.state == state.FAILED


@freeze_time("2012-11-13 10:00:15")
def test_checkpoint_in_the_future(
    metadata_handler,
    secrets_handler,
    catalog_handler,
    s3_handler,
    stripe_handler,
    env_config,
    logger,
    job_params,
):
    start_filter = datetime.now(pytz.timezone("UTC")) - timedelta(
        hours=3
    )  # Use a recent start_filter to simulate stop_filter in the future
    job_params["params"]["input"] = {
        "report_type": "card_payments_fees.transaction_level.2",
        "use_connected_account": True,
        "timestamp_field_name": "balance_debited_at",
        "columns": ["balance_debited_at", "name"],
        "start_filter": start_filter.strftime("%Y-%m-%dT%H:%M:%S"),
        "max_batch_hours": 24,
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

    # Should generate the report using the current timestamp as stop_filter
    stripe_handler.create_report.assert_called_with(
        report_type="card_payments_fees.transaction_level.2",
        start=pytz.utc.localize(datetime.strptime("2012-11-13T07:00:16", "%Y-%m-%dT%H:%M:%S")),
        stop=pytz.utc.localize(datetime.strptime("2012-11-13T10:00:15", "%Y-%m-%dT%H:%M:%S")),
        columns=["balance_debited_at", "name"],
        use_connected_account=True,
    )


@freeze_time("2012-11-13 10:00:15")
def test_skip_batch(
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
        "use_connected_account": True,
        "timestamp_field_name": "balance_debited_at",
        "columns": ["balance_debited_at", "name"],
        "start_filter": "2012-11-01T16:00:00",
        "max_batch_hours": 24,
        "empty_retry_timeout_in_seconds": 10800,  # 3 hours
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

    # Simulates empty report in last batch.
    catalog_handler.get_latest_api_entry.return_value = ("2012-11-06T06:00:00+00:00", 0, "2012-11-07T00:00:00+00:00")

    job.run()

    # Should generate the report skipping "max_batch_hours" of latest timestamp
    stripe_handler.create_report.assert_called_with(
        report_type="card_payments_fees.transaction_level.2",
        start=pytz.utc.localize(datetime.strptime("2012-11-07T00:00:00", "%Y-%m-%dT%H:%M:%S")),
        stop=pytz.utc.localize(datetime.strptime("2012-11-08T00:00:00", "%Y-%m-%dT%H:%M:%S")),
        columns=["balance_debited_at", "name"],
        use_connected_account=True,
    )

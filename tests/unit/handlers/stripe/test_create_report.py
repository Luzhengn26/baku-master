# Python Standard Library
from datetime import datetime, timedelta

# Third Party Dependencies
import pytest
import stripe
from freezegun import freeze_time

# Baku Dependencies
from baku import exceptions
from baku.handlers.stripe import StripeHandler


@freeze_time("2020-11-01 01:00:00")
@pytest.mark.parametrize(
    "report_run_reponse",
    [
        # Successful response
        {
            "id": "frr_1Hr2il2eZvKYlo2CVRFYHMPu",
            "object": "reporting.report_run",
            "created": 1606228939,
            "error": None,
            "livemode": True,
            "parameters": {"interval_end": 1525132800, "interval_start": 1522540800},
            "report_type": "balance.summary.1",
            "result": {
                "id": "file_1CoyB52eZvKYlo2CNsSN1co5",
                "object": "file",
                "created": 1531853139,
                "expires_at": None,
                "filename": "file_1CoyB52eZvKYlo2CNsSN1co5",
                "links": {
                    "object": "list",
                    "data": [],
                    "has_more": False,
                    "url": "/v1/file_links?file=file_1CoyB52eZvKYlo2CNsSN1co5",
                },
                "purpose": "finance_report_run",
                "size": 9863,
                "title": None,
                "type": "csv",
                "url": "https://files.stripe.com/v1/files/file_1CoyB52eZvKYlo2CNsSN1co5/contents",
            },
            "status": "succeeded",
            "succeeded_at": 1525192811,
        }
    ],
)
def test_create_report(report_run_reponse, mocker):
    stripe.reporting.ReportRun.create = mocker.Mock()
    stripe.reporting.ReportRun.create.return_value = report_run_reponse

    handler = StripeHandler("fake-platform-account", "fake-connected-account", "fake-secret-key")
    handler_response = handler.create_report(
        "sample_type", datetime.now(), datetime.now() + timedelta(hours=1), columns=[]
    )

    stripe.reporting.ReportRun.create.assert_called_with(
        parameters={
            "interval_end": 1604196000,
            "interval_start": 1604192400,
            "columns": [],
            "connected_account": "fake-connected-account",
        },
        report_type="sample_type",
        api_key="fake-secret-key",
        stripe_account="fake-platform-account",
    )

    assert handler_response == {
        "request": {
            "url": "https://api.stripe.com//v1/reporting/report_runs",
            "body": {
                "report_type": "sample_type",
                "parameters": {
                    "interval_end": 1604196000,
                    "interval_start": 1604192400,
                    "columns": [],
                    "connected_account": "fake-connected-account",
                },
            },
        },
        "response": {"body": report_run_reponse},
    }


@freeze_time("2020-11-01 01:00:00")
@pytest.mark.parametrize(
    "report_run_reponse",
    [
        # Error response
        {
            "id": None,
            "object": "reporting.report_run",
            "created": 1606228939,
            "error": "Report Failed.",
        }
    ],
)
def test_create_report_error(report_run_reponse, mocker):
    stripe.reporting.ReportRun.create = mocker.Mock()
    stripe.reporting.ReportRun.create.return_value = report_run_reponse

    with pytest.raises(
        exceptions.BakuError,
        match=r"POST https://api.stripe.com//v1/reporting/report_runs failed: Report Failed.",
    ):
        handler = StripeHandler("fake-platform-account", "fake-connected-account", "fake-secret-key")
        handler.create_report("sample_type", datetime.now(), datetime.now() + timedelta(hours=1), columns=[])

# Python Standard Library
from unittest.mock import patch

# Third Party Dependencies
import requests

# Baku Dependencies
from baku.handlers.salesforce import SalesforceHandler


def test_get_job_failures(salesforce_client, mocker):
    handler = SalesforceHandler(
        "test-user",
        "test-password",
        "consumer_key",
        "consumer_secret",
        security_token=None,
        host="http://n26--staging.lightning.force.com",
        timeout=30,
    )
    handler.client = salesforce_client

    # Mock API call to get job failures
    # @see: https://developer.salesforce.com/docs/atlas.en-us.api_asynch.meta/api_asynch/get_job_failed_results.htm
    base_request = mocker.Mock(
        get_request_url=lambda: "https://fake.salesforce.com/failures",
        get_headers=lambda: {"Authentication": "OAuth fake-token"},
    )
    salesforce_client.jobs.ingest.get.return_value = (None, base_request)
    response = mocker.Mock(
        spec=requests.models.Response,
        content=b'"sf__Id","sf__Error"\n"50c3c06a-ed13-4fd5-a8dc-f8d5f2c26844","INVALID_FIELD:Failed"',
    )

    with patch("requests.get", return_value=response) as failures_request:
        failures = list(handler.get_job_failures("fake-job-id"))

        # Test API call to get job failures.
        failures_request.assert_called_once_with(
            url="https://fake.salesforce.com/failures", headers={"Authentication": "OAuth fake-token"}
        )

        # Test results
        assert failures == [{"sf__Error": "INVALID_FIELD:Failed", "sf__Id": "50c3c06a-ed13-4fd5-a8dc-f8d5f2c26844"}]

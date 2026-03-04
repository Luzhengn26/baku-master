# Third Party Dependencies
import pytest
import SalesforcePy


@pytest.fixture
def input_creds(mocker):
    return {
        "username": "test_user",
        "password": "test_password",
        "consumer_key": "test_key",
        "consumer_secret": "test_secret",
    }


@pytest.fixture
def salesforce_client(mocker):
    # Mock client
    ingest_mock = mocker.Mock(spec=SalesforcePy.jobs.Ingest)
    jobs_mock = mocker.Mock(spec=SalesforcePy.jobs.Jobs, ingest=ingest_mock)
    client_mock = mocker.Mock(spec=SalesforcePy.sfdc.Client, jobs=jobs_mock)

    return client_mock

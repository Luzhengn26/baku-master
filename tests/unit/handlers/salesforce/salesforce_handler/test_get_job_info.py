# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import exceptions
from baku.handlers.salesforce import SalesforceHandler


@pytest.mark.parametrize("returned_status_code", [200, 400])
def test_get_job_info(returned_status_code, mocker):
    job_id = "test_job_id"
    input_creds = {
        "username": "test_user",
        "password": "test_password",
        "consumer_key": "test_key",
        "consumer_secret": "test_secret",
    }

    client_fn_mock = mocker.patch("SalesforcePy.client", spec=True)
    client_return_mock = mocker.MagicMock()
    client_fn_mock.return_value = client_return_mock

    client_return_mock.jobs.ingest.get.return_value = [
        {"state": "test_job_state"},
        mocker.MagicMock(status=returned_status_code),
    ]

    # instantiate a new handler
    handler = SalesforceHandler(**input_creds)

    if returned_status_code != 200:
        # assert that the proper exception is raised when the returned status is not 200
        with pytest.raises(exceptions.ResourceQueryError):
            handler.get_job_info(job_id)
            client_return_mock.jobs.ingest.get.assert_called_once_with(job_id=job_id)
    else:
        actual_job_info = handler.get_job_info(job_id)
        actual_job_state = handler.get_job_state(job_id)
        assert actual_job_info == {"state": "test_job_state"}
        assert actual_job_state == "test_job_state"
        client_return_mock.jobs.ingest.get.assert_called_with(job_id=job_id)
        assert 2 == client_return_mock.jobs.ingest.get.call_count

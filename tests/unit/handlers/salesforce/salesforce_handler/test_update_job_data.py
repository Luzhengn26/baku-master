# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import exceptions
from baku.handlers.salesforce import SalesforceHandler


@pytest.mark.parametrize("returned_status_code", [201, 400])
def test_upload_job_data(returned_status_code, mocker):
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

    client_return_mock.jobs.ingest.batches.return_value[1].status = returned_status_code

    # instantiate a new handler
    handler = SalesforceHandler(**input_creds)

    set_fn_mock = mocker.patch.object(handler, "_set_job_state", spec=True)

    if returned_status_code != 201:
        with pytest.raises(exceptions.ResourceQueryError):
            handler._upload_job_data(job_id, "test_data")
    else:
        handler._upload_job_data(job_id, "test_data")
        set_fn_mock.assert_called_once_with(job_id, "UploadComplete")

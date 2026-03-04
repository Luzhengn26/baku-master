# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import exceptions
from baku.handlers.salesforce import SalesforceHandler


@pytest.mark.parametrize("returned_status_code", [200, 400])
@pytest.mark.parametrize("job_state", ["Open", "UploadComplete", "Aborted", "JobComplete", "Failed", "Invalid"])
def test_set_job_state(job_state, returned_status_code, mocker):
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

    client_return_mock.jobs.ingest.update.return_value[1].status = returned_status_code

    # instantiate a new handler
    handler = SalesforceHandler(**input_creds)

    # assert that a ProgrammingError is raised when passing an invalid state
    if job_state not in ("Open", "UploadComplete", "Aborted", "JobComplete", "Failed"):
        with pytest.raises(exceptions.ProgrammingError):
            handler._set_job_state(job_id, job_state)
    # assert that a ResourceQueryError is raised when receiving a status code other than 200
    elif returned_status_code != 200:
        with pytest.raises(exceptions.ResourceQueryError):
            handler._set_job_state(job_id, job_state)
            client_return_mock.jobs.ingest.update.assert_called_once_with(job_id=job_id, state=job_state)
    # assert that the method was called correctly
    else:
        handler._set_job_state(job_id, job_state)
        client_return_mock.jobs.ingest.update.assert_called_once_with(job_id=job_id, state=job_state)

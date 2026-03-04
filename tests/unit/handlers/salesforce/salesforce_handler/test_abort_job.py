# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.salesforce import SalesforceHandler


@pytest.mark.parametrize("curr_job_state", ["Open", "UploadComplete", "Aborted", "JobComplete", "Failed"])
def test_abort_job(curr_job_state, mocker):
    job_id = "test_job_id"
    input_creds = {
        "username": "test_user",
        "password": "test_password",
        "consumer_key": "test_key",
        "consumer_secret": "test_secret",
    }

    # instantiate a new handler
    handler = SalesforceHandler(**input_creds)

    # patch aux functions
    get_fn_mock = mocker.patch.object(
        handler,
        "get_job_state",
        return_value=curr_job_state,
        spec=True,
    )
    set_fn_mock = mocker.patch.object(handler, "_set_job_state", spec=True)

    # perform a call to _abort_job
    handler._abort_job(job_id)

    # assert that the function makes an API call to fetch job state
    get_fn_mock.assert_called_once_with(job_id)

    # assert that the function performs an API call to change job state to "Aborted",
    # given that the job's current state is compatible
    if curr_job_state not in ("Aborted", "JobComplete", "Failed"):
        set_fn_mock.assert_called_once_with(job_id, "Aborted")

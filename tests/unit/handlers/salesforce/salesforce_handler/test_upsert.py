# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.salesforce import SalesforceHandler


@pytest.mark.parametrize(
    "input_args",
    [
        {
            "data": "test_data",
            "object_name": "test_object",
            "external_id_field_name": "test_field",
        },
        {
            "data": "test_data",
            "object_name": "test_object",
            "external_id_field_name": "test_field",
            "content_type": "CSV",
            "line_ending": "\r\n",
            "timeout": 30,
            "polling_interval": 5,
        },
    ],
)
def test_upsert(input_args, mocker):
    returned_job_id = "test_job_id"
    job_final_state = "JobComplete"
    input_creds = {
        "username": "test_user",
        "password": "test_password",
        "consumer_key": "test_key",
        "consumer_secret": "test_secret",
    }

    # instantiate a new handler
    handler = SalesforceHandler(**input_creds)

    # patch aux functions
    create_fn_mock = mocker.patch.object(
        handler,
        "_create_ingest_job",
        return_value=returned_job_id,
        spec=True,
    )
    upload_fn_mock = mocker.patch.object(handler, "_upload_job_data", spec=True)
    wait_fn_mock = mocker.patch.object(handler, "_wait_for_job", return_value=job_final_state, spec=True)

    actual_job_id, actual_final_state = handler.upsert(**input_args)

    create_fn_mock.assert_called_once_with(
        input_args["object_name"],
        "upsert",
        external_id_field_name=input_args["external_id_field_name"],
        content_type=input_args.get("content_type") or "CSV",
        line_ending=SalesforceHandler._SF_NEWLINE_MAPPING[input_args.get("line_ending") or "\n"],
    )

    upload_fn_mock.assert_called_once_with(returned_job_id, input_args["data"])

    wait_fn_mock.assert_called_once_with(
        returned_job_id,
        input_args.get("timeout") or 600,
        input_args.get("polling_interval") or 3,
    )

    assert actual_job_id == returned_job_id
    assert actual_final_state == job_final_state

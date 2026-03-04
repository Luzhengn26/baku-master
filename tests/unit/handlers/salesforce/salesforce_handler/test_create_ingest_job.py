# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import exceptions
from baku.handlers.salesforce import SalesforceHandler


@pytest.mark.parametrize("returned_job_id", ["test_job_id", None])
@pytest.mark.parametrize("returned_status_code", [200, 400])
@pytest.mark.parametrize(
    "input_args,expected_job_resource",
    [
        (
            {"object_name": "test_object", "operation": "upsert", "external_id_field_name": None},
            None,
        ),
        (
            {
                "object_name": "test_object",
                "operation": "upsert",
                "external_id_field_name": "test_field",
            },
            {
                "object": "test_object",
                "contentType": "CSV",
                "lineEnding": "LF",
                "operation": "upsert",
                "externalIdFieldName": "test_field",
            },
        ),
        (
            {
                "object_name": "test_object",
                "operation": "insert",
                "external_id_field_name": "test_field",
            },
            {
                "object": "test_object",
                "contentType": "CSV",
                "lineEnding": "LF",
                "operation": "insert",
            },
        ),
    ],
)
def test_create_ingest_job(input_args, expected_job_resource, returned_job_id, returned_status_code, mocker):
    input_creds = {
        "username": "test_user",
        "password": "test_password",
        "consumer_key": "test_key",
        "consumer_secret": "test_secret",
    }

    client_fn_mock = mocker.patch("SalesforcePy.client", spec=True)
    client_return_mock = mocker.MagicMock()
    client_fn_mock.return_value = client_return_mock

    client_return_mock.jobs.ingest.create.return_value = [
        {"id": returned_job_id},
        mocker.MagicMock(status=returned_status_code),
    ]

    # instantiate a new handler
    handler = SalesforceHandler(**input_creds)

    # assert that the function properly validates mandatory fields for upsert operation.
    if input_args["operation"] == "upsert" and not input_args["external_id_field_name"]:
        with pytest.raises(exceptions.InvalidArgumentError):
            handler._create_ingest_job(**input_args)
    # assert that an exception is raised when the status code is not 200 or when the API doesn't
    # return a job_id.
    elif returned_status_code != 200 or not returned_job_id:
        with pytest.raises(exceptions.ResourceQueryError):
            handler._create_ingest_job(**input_args)
            client_return_mock.jobs.ingest.create.assert_called_once_with(job_resource=expected_job_resource)
    # assert that the job resource is correctly generated, and the API method is correctly called
    else:
        actual_job_id = handler._create_ingest_job(**input_args)
        client_return_mock.jobs.ingest.create.assert_called_once_with(job_resource=expected_job_resource)
        assert actual_job_id == returned_job_id

# Python Standard Library
from unittest.mock import patch

# Third Party Dependencies
import pytest
from starlette.testclient import TestClient

# Baku Dependencies
from api.main import app


@pytest.mark.parametrize(
    "jira_ticket, s3_file_url, table_name, delimiter, requester_email, owner_email, expected_status_code, expected_response_body",
    [
        ################################################################################################################
        # Everything is ideal
        ################################################################################################################
        (
            "JIR-999",
            "s3://n26-etl/@data_uploads/tester/tester.csv",
            "tester",
            '","',
            "abc@n26.com",
            "foo@n26.com",
            201,
            "https://github.com/n26/baku/pulls/0000",
        ),
        (
            "JIR-999",
            "s3://n26-etl/@data_uploads/tester/tester.csv",
            "tester",
            '","',
            "abc@n26.com",
            "",
            201,
            "https://github.com/n26/baku/pulls/0000",
        ),
        ################################################################################################################
        # Invalid requester email
        ################################################################################################################
        (
            "JIR-999",
            "s3://n26-etl/@data_uploads/tester/tester.csv",
            "tester",
            '","',
            "abc@n266.com",
            "foo@n26.com",
            403,
            None,
        ),
    ],
)
@patch("api.tasks.create_csv_extract_pipeline")
def test_csv_extract_automation(
    create_csv_extract_pipeline,
    jira_ticket,
    s3_file_url,
    table_name,
    delimiter,
    requester_email,
    owner_email,
    expected_status_code,
    expected_response_body,
):
    create_csv_extract_pipeline.return_value = {"html_url": expected_response_body}

    client = TestClient(app)
    response = client.post(
        "/automation/csv_extract",
        data={
            "related_jira_ticket": jira_ticket,
            "s3_file_url": s3_file_url,
            "table_name": table_name,
            "delimiter": delimiter,
            "pipeline_owner_email": owner_email,
        },
        headers={"x-forwarded-email": requester_email},
    )

    assert response.status_code == expected_status_code

    if not response.is_error:
        create_csv_extract_pipeline.assert_called_with(
            jira_ticket=jira_ticket,
            s3_file_url=s3_file_url,
            table_name=table_name,
            delimiter=delimiter,
            requester_email=requester_email,
            owner_email=owner_email,
        )
        assert (
            response.content.decode("utf-8")
            == f'"Please follow the link to review the Pull Request and deploy the pipeline: {expected_response_body}"'
        )
    else:
        create_csv_extract_pipeline.assert_not_called()

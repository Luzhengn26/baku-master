# Python Standard Library
from unittest.mock import patch

# Third Party Dependencies
import pytest
from starlette.testclient import TestClient

# Baku Dependencies
from api.main import app


@pytest.mark.parametrize(
    "jira_ticket, sheet_url, tab_name, requester_email, owner_email, expected_status_code, expected_response_body",
    [
        ################################################################################################################
        # Everything is ideal
        ################################################################################################################
        (
            "JIR-999",
            "https://docs.google.com/spreadsheets/d/ABCabcDEFdefGHIghiJKLklmNOP123456789/edit?pli=1#gid=0",
            "public",
            "abc@n26.com",
            "foo@n26.com",
            201,
            "https://github.com/n26/baku/pulls/0000",
        ),
        (
            "JIR-999",
            "https://docs.google.com/spreadsheets/d/ABCabcDEFdefGHIghiJKLklmNOP123456789/edit?pli=1#gid=0",
            "public",
            "abc@n26.com",
            "",
            201,
            "https://github.com/n26/baku/pulls/0000",
        ),
        ################################################################################################################
        # Invalid requester email
        ################################################################################################################
        (
            # Test well functioning of the API endpoint when requester email is not from n26.com domain
            "JIR-999",
            "https://docs.google.com/spreadsheets/d/12345678/edit?pli=1#gid=0",
            "public",
            "stranger@n27.com",
            "foo@n26.com",
            403,
            None,
        ),
    ],
)
@patch("api.tasks.create_google_sheet_pipeline")
@patch("api.tasks.get_google_sheet_credentials")
def test_google_sheet_automation(
    get_google_sheet_credentials,
    create_google_sheet_pipeline,
    sheet_credentials,
    jira_ticket,
    sheet_url,
    tab_name,
    requester_email,
    owner_email,
    expected_status_code,
    expected_response_body,
):
    create_google_sheet_pipeline.return_value = {"html_url": expected_response_body}
    get_google_sheet_credentials.return_value = sheet_credentials

    client = TestClient(app)
    response = client.post(
        "/automation/google_sheets",
        data={
            "related_jira_ticket": jira_ticket,
            "sheet_url": sheet_url,
            "tab_name": tab_name,
            "pipeline_owner_email": owner_email,
        },
        headers={"x-forwarded-email": requester_email},
    )

    assert response.status_code == expected_status_code

    if not response.is_error:
        create_google_sheet_pipeline.assert_called_with(
            jira_ticket=jira_ticket,
            sheet_url=sheet_url,
            tab_name=tab_name,
            requester_email=requester_email,
            owner_email=owner_email,
        )
        assert (
            response.content.decode("utf-8")
            == f'"Please follow the link to review the Pull Request and deploy the pipeline: {expected_response_body}"'
        )
    else:
        create_google_sheet_pipeline.assert_not_called()

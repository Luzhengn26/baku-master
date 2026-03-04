# Third Party Dependencies
import pytest
import requests

# Baku Dependencies
from baku import exceptions
from baku.handlers.khoros import KhorosCareHandler


@pytest.mark.parametrize(
    "test_case",
    [
        {
            "status_code": 200,
            "response_content": {
                "status": "PASS",
                "request": None,
                "message": None,
                "result": {
                    "workflowId": "733d1563-ef78-3f67-bccd-01b2a49a4f81",
                    "runId": "23Ery2aVtB8iNd6beMzl15e7SX0p0IQNP9D5quJZev2Gk=",
                    "downloadUrl": "",
                    "statusUrl": (
                        "https://analytics-api-emea.app.lithium.com/api/public/reports"
                        "/report/<some_uuid>/<some_report_id>/status?companyKey=n26"
                    ),
                },
            },
            "expected_error": exceptions.ApiError,
        },
    ],
)
def test_generate_report(test_case, mocker):
    api_response = requests.models.Response()
    api_response.status_code = test_case["status_code"]
    api_response.json = mocker.Mock()
    api_response.json.return_value = test_case["response_content"]

    requests.Session.post = mocker.Mock()
    requests.Session.post.return_value = api_response

    handler = KhorosCareHandler("fake-user", "fake-pass")
    response = handler.generate_report(
        report_name="fake_report",
        query_params={"fake-query-param": "fake-value"},
        body_params={"fake-body-param": "fake-value"},
    )
    assert response.json() == test_case["response_content"]


@pytest.mark.parametrize(
    "test_case",
    [
        # Error responses
        {
            "status_code": 403,
            "response_content": {},
            "expected_error": exceptions.ApiError,
        },
        {
            "status_code": 200,
            "response_content": {
                "status": "FAIL",
                "request": None,
                "message": None,
                "result": "Start time is more than 18 months ago ( 549 days). Are you using milliseconds?",
            },
            "expected_error": exceptions.ApiError,
        },
    ],
)
def test_create_report_error(test_case, mocker):
    api_response = requests.models.Response()
    api_response.status_code = test_case["status_code"]
    api_response.json = mocker.Mock()
    api_response.json.return_value = test_case["response_content"]

    requests.Session.post = mocker.Mock()
    requests.Session.post.return_value = api_response

    with pytest.raises(test_case["expected_error"]):
        handler = KhorosCareHandler("fake-user", "fake-pass")
        handler.generate_report(
            report_name="fake_report",
            query_params={"fake-query-param": "fake-value"},
            body_params={"fake-body-param": "fake-value"},
        )
